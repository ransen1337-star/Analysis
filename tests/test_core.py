import concurrent.futures
from io import BytesIO
import json
import os
import subprocess
import sys
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import patch
import zipfile
import httpx

STATE = tempfile.TemporaryDirectory(prefix='cortex-tests-')
os.environ['CORTEX_STATE_DIR'] = STATE.name
os.environ['CORTEX_SHARE_CARD_RENDERER'] = 'cairosvg'
os.environ['CORTEX_SHARE_CARD_GPU'] = '0'
from fastapi.testclient import TestClient
from main.api.app import create_app
from webui.backend import access
from main import config as local_config
from main.core import update_service
from main.core.cache import TTLCache
from main.services.card_document import CardDocument, document_svg, render_document
from main.services.github.parser import GithubParserService, GithubExtractionError, build_cortex_card_data
from main.services.utils import fetch_safe_image


def document():
    return {'version':1,'data':{'title':'Cortex 测试','canonical_url':'https://github.com/example/repo','author':{'name':'Example'},'primary_metrics':[{'label':'stars','value':'12'}]},'style':{}}

class CoreTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.state = Path(self.directory.name)
        self.patches = [patch.object(local_config,'LOCAL_CONFIG_PATH',self.state/'config.json'),
                        patch.object(access,'LOCAL_CONFIG_PATH',self.state/'config.json'),
                        patch.object(access,'AUTH_PATH',self.state/'auth.json'),
                        patch.object(access,'_RUNTIME',{'access_mode':'local','trusted_proxies':'','public_url':'','guest_test':False,'guest_editor':False,'guest_docs':False,'anonymous_api':False})]
        for item in self.patches:
            item.start(); self.addCleanup(item.stop)
        access.ATTEMPTS.clear()
        self.client = TestClient(create_app(),base_url='http://localhost')

    def test_health_schema_and_spa(self):
        self.assertEqual(self.client.get('/health').status_code,200)
        self.assertIn('/api/v1/github/repository',self.client.get('/openapi.json').json()['paths'])
        self.assertEqual(self.client.get('/console/editor').status_code,200)
        self.assertEqual(self.client.get('/console/missing.js').status_code,404)

    def test_manual_release_check_bypasses_release_cache(self):
        with patch.object(update_service, 'latest_release', return_value={'available':True,'version':'v1.2.1'}) as latest:
            response = self.client.get('/api/v1/console/updates/release?refresh=true')
        self.assertEqual(response.status_code, 200)
        latest.assert_called_once_with(refresh=True)

    def test_renderer_stress_console_api(self):
        status = self.client.get('/api/v1/console/renderer-stress')
        self.assertEqual(status.status_code,200)
        self.assertIn(status.json()['status'], {'idle','running','queued','complete','failed'})
        report = self.client.get('/api/v1/console/renderer-stress/report')
        self.assertEqual(report.status_code,200)
        self.assertIn('markdown',report.json())
        with patch('webui.backend.routes.renderer_stress.start',return_value={'status':'queued'}) as start:
            response=self.client.post('/api/v1/console/renderer-stress',json={'requests':120,'workers':6,'renderer':'chromium','device':'gpu','preset':'quality'})
            self.assertEqual(response.status_code,200)
            start.assert_called_once_with({'requests':120,'workers':6,'renderer':'chromium','device':'gpu','preset':'quality'})
        invalid=self.client.post('/api/v1/console/renderer-stress',json={'requests':120,'workers':6,'renderer':'cairosvg','device':'gpu','preset':'quality'})
        self.assertEqual(invalid.status_code,422)

    def test_local_boundary_origin_and_host(self):
        self.assertEqual(self.client.get('/health',headers={'host':'evil.example'}).status_code,403)
        self.assertEqual(self.client.post('/api/v1/console/restart',headers={'origin':'https://evil.example'}).status_code,403)
        self.assertEqual(self.client.get('/api/v1/console/state',headers={'x-forwarded-for':'1.2.3.4'}).status_code,401)
        remote = TestClient(create_app(),base_url='http://localhost',client=('203.0.113.5',1234))
        self.assertEqual(remote.get('/health').status_code,403)

    def test_config_does_not_pollute_environment(self):
        with patch.dict(os.environ,{},clear=True):
            local_config.save_local_config({'renderer':'cairosvg'})
            local_config.save_local_config({'renderer':'chromium'})
            self.assertEqual(local_config.get_setting('renderer'),'chromium')
            self.assertNotIn('CORTEX_SHARE_CARD_RENDERER',os.environ)
        self.assertEqual(self.client.put('/api/v1/console/settings',json={'max_concurrency':0}).status_code,422)

    def test_stop_service_route_queues_authenticated_stop(self):
        with patch('webui.backend.routes.updates.request_stop', return_value={'stage':'stopping'}) as stop:
            response=self.client.post('/api/v1/console/stop')
            self.assertEqual(response.status_code,200)
            self.assertEqual(response.json()['stage'],'stopping')
            stop.assert_called_once_with()

    def test_video_platform_uses_current_route_module(self):
        from starlette.requests import Request
        request = Request({'type':'http', 'method':'GET', 'path':'/api/v1/video-analysis',
                           'query_string':b'url=https%3A%2F%2Fwww.bilibili.com%2Fvideo%2FBV123',
                           'headers':[], 'server':('localhost',80), 'scheme':'http'})
        self.assertEqual(access.api_platform(request), 'bilibili')

    def test_remote_requires_bootstrap_and_public_https(self):
        self.assertEqual(self.client.put('/api/v1/console/settings',json={'access_mode':'lan'}).status_code,400)
        self.assertEqual(self.client.put('/api/v1/console/password',json={'password':'correct-test-password'}).status_code,200)
        self.assertEqual(self.client.put('/api/v1/console/settings',json={'access_mode':'public'}).status_code,400)
        self.assertEqual(self.client.put('/api/v1/console/settings',json={'access_mode':'lan'}).status_code,200)
        # Saved policy applies at restart, preserving access to the restart operation.
        self.assertTrue(self.client.get('/api/v1/console/auth/session').json()['authenticated'])

    def test_session_csrf_api_key_and_revoke(self):
        access.set_admin_password('correct-test-password')
        access._RUNTIME['access_mode']='lan'
        local_config.save_local_config({'api_enabled':True})
        self.assertEqual(self.client.get('/api/v1/github/rate-limit').status_code,401)
        self.assertEqual(self.client.post('/api/v1/console/auth/login',json={'password':'wrong'}).status_code,401)
        login = self.client.post('/api/v1/console/auth/login',json={'password':'correct-test-password'})
        self.assertEqual(login.status_code,200)
        csrf = login.json()['csrf']
        self.assertEqual(self.client.post('/api/v1/console/keys',json={'name':'test'}).status_code,403)
        created = self.client.post('/api/v1/console/keys',json={'name':'test'},headers={'x-csrf-token':csrf})
        token = created.json()['key']
        guest = TestClient(create_app(),base_url='http://localhost')
        self.assertEqual(guest.get('/api/v1/share-card/render-metrics',headers={'authorization':'Bearer '+token}).status_code,200)
        self.assertEqual(guest.get('/api/v1/console/state',headers={'authorization':'Bearer '+token}).status_code,401)
        identifier = self.client.get('/api/v1/console/keys').json()[0]['id']
        self.client.delete('/api/v1/console/keys/'+identifier,headers={'x-csrf-token':csrf})
        self.assertEqual(guest.get('/api/v1/share-card/render-metrics',headers={'authorization':'Bearer '+token}).status_code,401)

    def test_guest_permissions_are_separate(self):
        access._RUNTIME.update(access_mode='lan',guest_editor=True)
        self.assertEqual(self.client.post('/api/v1/console/cards/validate',json=document()).status_code,200)
        self.assertEqual(self.client.get('/api/v1/console/keys').status_code,401)
        self.assertEqual(self.client.get('/openapi.json').status_code,401)
        self.assertFalse(self.client.get('/api/v1/console/auth/session').json()['permissions']['test'])

    def test_safe_card_validation_and_render(self):
        candidate = document()
        candidate['data']['author']['badge_markup']='<script/>'
        self.assertEqual(self.client.post('/api/v1/console/cards/validate',json=candidate).status_code,422)
        candidate = document();candidate['style']={'text_color':'url(file:///etc/passwd)'}
        self.assertEqual(self.client.post('/api/v1/console/cards/validate',json=candidate).status_code,422)
        candidate = document();candidate['style']={'transparent':True,'text_color':'#123456','title_size':30}
        svg = self.client.post('/api/v1/console/cards/render',json={'document':candidate,'mode':'svg'})
        self.assertEqual(svg.status_code,200)
        self.assertIn('#123456',svg.text)
        self.assertIn('font-size="30"',svg.text)
        with patch.dict(os.environ, {'CORTEX_SHARE_CARD_RENDERER':'auto'}):
            png = self.client.post('/api/v1/console/cards/render',json={'document':candidate,'mode':'png','preset':'performance'})
        self.assertEqual(png.status_code,200)
        self.assertTrue(png.content.startswith(b'\x89PNG'))
        from PIL import Image
        image = Image.open(BytesIO(png.content))
        self.assertEqual(image.size,(1200,630))
        self.assertEqual(image.getpixel((0,0))[3],0)

    def test_unknown_font_does_not_silently_fallback(self):
        candidate=document();candidate['style']={'font_id':'missing'}
        result=self.client.post('/api/v1/console/cards/render',json={'document':candidate})
        self.assertEqual(result.status_code,422)

    def test_private_repository_rejected_and_languages_real(self):
        private = [False]
        calls=[]
        def handler(request):
            calls.append(str(request.url))
            if request.url.path.endswith('/languages'): data={'Python':900,'TypeScript':100}
            elif request.url.path.endswith('/contributors'): data=[]
            else: data={'full_name':'example/repo','name':'repo','private':private[0],'owner':{'login':'example'}}
            return httpx.Response(200,json=data)
        client=httpx.Client(transport=httpx.MockTransport(handler))
        service=GithubParserService(client)
        result=service.fetch('https://github.com/example/repo')
        self.assertEqual([item.share for item in build_cortex_card_data(result).sidebar.languages],[900,100])
        count=len(calls);service.fetch('https://github.com/example/repo');self.assertEqual(len(calls),count)
        private[0]=True
        with self.assertRaises(GithubExtractionError):
            GithubParserService(client).fetch('https://github.com/example/private')

    def test_asset_boundary(self):
        for url in ['https://127.0.0.1/internal','https://example.com/image.png','file:///etc/passwd','https://user:password@avatars.githubusercontent.com/x']:
            with self.assertRaises(ValueError): fetch_safe_image(url)
        image=BytesIO()
        from PIL import Image
        Image.new('RGB',(4,4)).save(image,format='PNG')
        def handler(request):
            if request.url.path=='/redirect':
                return httpx.Response(302,headers={'location':'https://127.0.0.1/internal'})
            return httpx.Response(200,content=image.getvalue(),headers={'content-type':'image/png'})
        with patch('socket.getaddrinfo',return_value=[(2,1,6,'',('8.8.8.8',443))]):
            with httpx.Client(transport=httpx.MockTransport(handler)) as client:
                self.assertEqual(fetch_safe_image('https://avatars.githubusercontent.com/x',client=client)[1],'image/png')
                with self.assertRaises(ValueError):fetch_safe_image('https://avatars.githubusercontent.com/redirect',client=client)

    def test_cache_coalesces_and_expires(self):
        cache=TTLCache(ttl=.02,capacity=2)
        calls=[]
        def factory(): calls.append(1);time.sleep(.01);return 42
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            self.assertEqual(list(pool.map(lambda _:cache.get('a',factory),range(4))),[42]*4)
        self.assertEqual(len(calls),1)
        time.sleep(.03);cache.get('a',factory);self.assertEqual(len(calls),2)

    def test_archive_traversal_and_restore_path(self):
        bundle=self.state/'bad.zip'
        with zipfile.ZipFile(bundle,'w') as archive:archive.writestr('../escape','bad')
        with self.assertRaises(ValueError):update_service.extract_bundle(bundle,self.state/'release')
        with self.assertRaises(ValueError):update_service.request_restore('../other')

    def test_update_failure_preserves_active_release(self):
        active=self.state/'active.json';local_config.atomic_json(active,{'version':'original'})
        state=self.state/'update.json'
        with patch.object(update_service,'ACTIVE_PATH',active),patch.object(update_service,'UPDATE_STATE_PATH',state),patch.object(update_service,'latest_release',side_effect=RuntimeError('offline')):
            update_service._UPDATE_LOCK.acquire()
            update_service._perform_update()
            self.assertEqual(json.loads(active.read_text())['version'],'original')
            self.assertEqual(json.loads(state.read_text())['stage'],'failed')
            self.assertFalse(update_service._UPDATE_LOCK.locked())

    def test_auto_renderer_uses_resvg_and_falls_back(self):
        from main.services.share_card import rasterizer
        from PIL import Image
        png = BytesIO()
        Image.new('RGBA',(1200,630),(1,2,3,255)).save(png,format='PNG')
        with patch.object(rasterizer,'get_setting',side_effect=lambda key: {'renderer':'auto','device':'auto','render_timeout':30}.get(key)), \
             patch.object(rasterizer,'resolve_resvg_path',return_value='/tmp/resvg'), \
             patch.object(rasterizer,'cairosvg',object()):
            self.assertEqual(rasterizer.resolve_share_card_renderer(),'resvg')
            with patch.object(rasterizer,'resolve_share_card_renderer',return_value='resvg'), \
                 patch.object(rasterizer,'render_svg_with_resvg',side_effect=rasterizer.ShareCardRenderError('unsupported')), \
                 patch.object(rasterizer,'render_svg_with_cairosvg',return_value=png.getvalue()):
                output=rasterizer.render_svg_to_png_bytes('<svg/>',rasterizer.SHARE_CARD_PNG_PRESETS['performance'])
                self.assertEqual(output,png.getvalue())
                self.assertEqual(rasterizer.LAST_EXECUTION['renderer'],'cairosvg')

    def test_render_metrics_survive_incompatible_legacy_gpu_config(self):
        from main.services.share_card import rasterizer
        with patch.object(rasterizer,'get_setting',side_effect=lambda key: {'renderer':'cairosvg','device':'gpu'}.get(key)):
            metrics = rasterizer.get_share_card_render_metrics()
        self.assertEqual(metrics['renderer_mode'],'cairosvg')
        self.assertEqual(metrics['configuration_error'],'GPU execution requires Chromium')

    def test_console_state_survives_incompatible_legacy_gpu_config(self):
        from main.services.share_card import rasterizer
        with patch.object(rasterizer,'get_setting',side_effect=lambda key, default=None: {'renderer':'cairosvg','device':'gpu'}.get(key, default)):
            response = self.client.get('/api/v1/console/state')
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.json()['renderer']['configuration_error'],'GPU execution requires Chromium')

    def test_restore_activates_selected_release(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory); active=root/'active.json'; state=root/'state.json'
            python=root/'python';python.touch()
            update_service.atomic_json(active,{'root':'new-release','version':'new'})
            point=root/'restore'/'point';point.mkdir(parents=True)
            update_service.atomic_json(point/'metadata.json',{'active':{'root':'old-release','python':str(python),'version':'old'},'version':'old'})
            with patch.object(update_service,'ACTIVE_PATH',active), patch.object(update_service,'UPDATE_STATE_PATH',state), \
                 patch.object(update_service,'RESTORE_ROOT',root/'restore'), patch.object(update_service,'create_restore_point',return_value={'id':'backup'}), \
                 patch.object(update_service,'_restart'):
                update_service._UPDATE_LOCK.acquire()
                update_service._perform_restore('point')
                self.assertEqual(json.loads(active.read_text())['version'],'old')
                self.assertEqual(json.loads(state.read_text())['stage'],'restore')
                update_service._UPDATE_LOCK.release()


class RefactorTests(unittest.TestCase):
    def test_dependency_tools_import_without_application_packages(self):
        script = 'import sys; import main.core.dependencies; assert "pydantic" not in sys.modules'
        result = subprocess.run(
            [sys.executable, "-S", "-c", script],
            cwd=Path(__file__).resolve().parents[1], capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_project_environment_file_and_shell_precedence(self):
        from main.config.environment import load_project_environment
        with tempfile.TemporaryDirectory() as directory:
            env_file = Path(directory) / ".env"
            env_file.write_text(
                "CORTEX_PUBLIC_URL=https://cards.example/path#section\n"
                "CORTEX_NOTE=\"two words\"\n"
                "export CORTEX_PORT=9000\n"
                "CORTEX_HOST=127.0.0.1 # local only\n",
                encoding="utf-8",
            )
            with patch.dict(os.environ, {"CORTEX_PORT": "9100"}, clear=True):
                loaded = load_project_environment(env_file)
                self.assertIn("CORTEX_PUBLIC_URL", loaded)
                self.assertEqual(os.environ["CORTEX_PUBLIC_URL"], "https://cards.example/path#section")
                self.assertEqual(os.environ["CORTEX_NOTE"], "two words")
                self.assertEqual(os.environ["CORTEX_HOST"], "127.0.0.1")
                self.assertEqual(os.environ["CORTEX_PORT"], "9100")

    def test_environment_mapping_covers_configuration_fields(self):
        from main.config.schema import DEFAULTS, METADATA
        self.assertEqual(
            [key for key in DEFAULTS if not METADATA[key].get("env")],
            [],
        )

    def test_package_facades_do_not_eagerly_import_routes_or_parsers(self):
        script = (
            "import sys; from main.api.examples import BILIBILI_VIDEO_ANALYSIS_EXAMPLES; "
            "assert 'main.api.app' not in sys.modules; "
            "from main.services.utils import create_http_client; "
            "assert 'main.services.bilibili.parser' not in sys.modules"
        )
        environment = dict(os.environ, CORTEX_STATE_DIR=tempfile.mkdtemp())
        subprocess.run([sys.executable, "-c", script], cwd=Path(__file__).resolve().parents[1], env=environment, check=True)
    def test_partial_settings_and_environment_overrides(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(local_config,'LOCAL_CONFIG_PATH',Path(directory)/'config.json'), patch.object(access,'LOCAL_CONFIG_PATH',Path(directory)/'config.json'):
            client = TestClient(create_app(),base_url='http://localhost')
            self.assertEqual(client.put('/api/v1/console/settings',json={'default_mode':'svg'}).status_code,200)
            result = client.put('/api/v1/console/settings',json={'default_preset':'quality'}).json()
            self.assertEqual(result['settings']['default_mode'],'svg')
            self.assertFalse(result['restart_required'])
            self.assertEqual(client.put('/api/v1/console/settings',json={'unknown':42}).status_code,400)
            self.assertEqual(client.put('/api/v1/console/settings',json={'gpu':False,'max_concurrency':0}).status_code,422)
            with patch.dict(os.environ,{'CORTEX_PORT':'9001'}):
                self.assertEqual(local_config.get_setting('port'),9001)
                self.assertIn('port',local_config.safe_config_view()['environment_overrides'])

    def test_legacy_empty_configuration(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(local_config,'LOCAL_CONFIG_PATH',Path(directory)/'config.json'):
            local_config.atomic_json(local_config.LOCAL_CONFIG_PATH,{'max_concurrency':'','gpu':'0'})
            self.assertEqual(local_config.get_setting('max_concurrency'),4)
            local_config.save_local_config({'default_mode':'svg'})
            self.assertEqual(local_config.get_setting('default_mode'),'svg')

    def test_gpu_failure_is_explicit_and_budget_respects_memory(self):
        from main.services.share_card import rasterizer, hardware
        with patch.object(rasterizer,'get_setting',side_effect=lambda key: {'device':'gpu'}.get(key)), patch.object(hardware,'gpu_status',return_value={'available':False}):
            with self.assertRaises(rasterizer.ShareCardRenderError):
                rasterizer.is_share_card_gpu_enabled()
        with patch.object(hardware,'resources',return_value={'cpu_cores':16,'available_memory_mb':1100}):
            self.assertEqual(hardware.recommended_concurrency('throughput'),2)

    def test_layout_measurements_and_boundaries(self):
        from webui.backend.layout_preview import measured_preview, validate_positions
        from main.services.card_document import CardStyle, ElementOffset
        for platform in ('bilibili','douyin','github'):
            style = CardStyle(layout={'bilibili':'landscape','douyin':'portrait','github':'github'}[platform])
            boxes = measured_preview(platform,style)
            self.assertTrue(any(box['id']=='title' for box in boxes))
            validate_positions(platform,style)
            style.positions['title'] = ElementOffset(x=-1200,y=0)
            with self.assertRaises(ValueError):validate_positions(platform,style)

if __name__=='__main__':unittest.main()
