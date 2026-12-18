import os
os.environ.setdefault('DJANGO_SETTINGS_MODULE','settings')
from django.core.wsgi import get_wsgi_application
from waitress import serve
if __name__=='__main__':
 print('EnergyDesk running at http://127.0.0.1:8765',flush=True)
 serve(get_wsgi_application(),host=os.environ.get('ENERGY_BIND','127.0.0.1'),port=int(os.environ.get('ENERGY_PORT','8765')),threads=4)
