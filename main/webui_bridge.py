"""Optional WebUI adapter. Remove this file and webui/ for a standalone API."""


def install(app, services):
    from main.config import get_setting
    if not get_setting('webui_enabled'):
        return
    from webui.backend.access import access_middleware
    from webui.backend.routes import register_console_routes, register_assets
    app.middleware('http')(access_middleware)
    register_console_routes(app, services=services)
    register_assets(app)


def configure_cli(parser):
    parser.add_argument('--set-admin-password', action='store_true')


def prepare_launch(args):
    import getpass
    from main.config import get_setting, load_local_config
    if not get_setting('webui_enabled'):
        return False
    from webui.backend.access import set_admin_password
    if args.set_admin_password:
        password = getpass.getpass('New administrator password (12+ characters): ')
        if password != getpass.getpass('Confirm password: '):
            raise SystemExit('Passwords do not match')
        set_admin_password(password)
        print('Administrator password saved')
        return True
    if get_setting('access_mode') != 'local' and not load_local_config().get('admin_password_hash'):
        raise SystemExit('Set an administrator password first: python start.py --set-admin-password')
    return False


def release_files():
    return ['webui/backend', 'webui/__init__.py', 'webui/dist']


def validate_release(root):
    if not (root/'webui/backend/routes.py').is_file() or not (root/'webui/dist/index.html').is_file():
        raise ValueError('Incomplete WebUI extension')
