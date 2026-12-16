"""Use the HTTPS scheme supplied by the reverse proxy in production."""

from werkzeug.middleware.proxy_fix import ProxyFix

from ckan_wsgi import application

application = ProxyFix(application, x_for=0, x_proto=1)
