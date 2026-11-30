"""Exercise the API in an extracted standalone bundle, without network requests."""
from fastapi.testclient import TestClient
from main.api.app import create_app
from main.services.share_card.rasterizer import render_share_card_image

class Service:
    def __init__(self, platform):
        self.platform = platform
    def supports_url(self, url):
        return self.platform in url
    def parse(self, url):
        from main.services.models import VideoAnalysisResponse, GithubRepositoryResponse
        if self.platform=='github':
            return GithubRepositoryResponse(product='Cortex',platform='github',input_url=url,canonical_url=url,repository_id='example/repo',owner='example',name='repo')
        return VideoAnalysisResponse(product='Cortex',platform=self.platform,input_url=url,canonical_url=url,video_id='123',title='Mock video',metrics={},video_source={'source_mode':'single_file'},cover_source={})
    def build_share_card_svg(self, *args, **kwargs):
        return '<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="630"><text x="30" y="60">Cortex 中文</text></svg>'

client = TestClient(create_app(bilibili_service=Service('bilibili'),douyin_service=Service('douyin'),github_service=Service('github')),
                    base_url='http://core.example',client=('203.0.113.8',4321))
assert client.get('/health').status_code == 200
assert client.get('/openapi.json').status_code == 200
assert client.get('/console/').status_code == 404
for platform in ('bilibili','douyin','github'):
    endpoint='repository' if platform=='github' else 'video-analysis'
    parsed=client.get(f'/api/v1/{platform}/{endpoint}',params={'url':f'https://{platform}.com/example'})
    assert parsed.status_code==200,(platform,parsed.text)
    assert parsed.json()['platform']==platform
    response = client.get(f'/api/v1/{platform}/share-card',params={'url':f'https://{platform}.com/example','mode':'svg'})
    assert response.status_code == 200,(platform,response.text)
content, media = render_share_card_image(Service('').build_share_card_svg(),mode='png',png_preset='performance')
assert content.startswith(b'\x89PNG') and media=='image/png'
print('Standalone core: remote unkeyed API, three parsing and card routes, SVG and PNG passed')
