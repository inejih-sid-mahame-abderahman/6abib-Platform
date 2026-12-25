import os
from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "naje7.settings")

# Init Django first
django_asgi_app = get_asgi_application()

# Import channels after django setup
from channels.routing import ProtocolTypeRouter, URLRouter
# If you don't have a routing.py file yet, uncomment this line:
# from core.routing import websocket_urlpatterns 

application = ProtocolTypeRouter({
    "http": django_asgi_app,
    # If you have websockets, add this:
    # "websocket": URLRouter(websocket_urlpatterns)
})