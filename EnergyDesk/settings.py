from pathlib import Path
import os,secrets
BASE_DIR=Path(__file__).resolve().parent
key=BASE_DIR/'data/.secret'
if not key.exists():key.write_text(secrets.token_urlsafe(64))
SECRET_KEY=key.read_text()
DEBUG=False
ALLOWED_HOSTS=os.environ.get('ENERGY_HOSTS','localhost,127.0.0.1,testserver').split(',')
ROOT_URLCONF='app'
INSTALLED_APPS=['django.contrib.auth','django.contrib.contenttypes','django.contrib.sessions','django.contrib.messages','django.contrib.admin','django.contrib.staticfiles']
STATIC_URL='/static/'
MIDDLEWARE=['django.middleware.security.SecurityMiddleware','django.contrib.sessions.middleware.SessionMiddleware','django.middleware.common.CommonMiddleware','django.middleware.csrf.CsrfViewMiddleware','django.contrib.auth.middleware.AuthenticationMiddleware','django.contrib.messages.middleware.MessageMiddleware','django.middleware.clickjacking.XFrameOptionsMiddleware']
DATABASES={'default':{'ENGINE':'django.db.backends.sqlite3','NAME':os.environ.get('ENERGY_DB',str(BASE_DIR/'data/energy.sqlite3')),'OPTIONS':{'timeout':20}}}
TEMPLATES=[{'BACKEND':'django.template.backends.django.DjangoTemplates','DIRS':[BASE_DIR/'templates'],'APP_DIRS':True,'OPTIONS':{'context_processors':['django.template.context_processors.request','django.contrib.auth.context_processors.auth','django.contrib.messages.context_processors.messages']}}]
TIME_ZONE='Africa/Harare'
USE_TZ=True
LOGIN_URL='/login/'
LOGIN_REDIRECT_URL='/'
LOGOUT_REDIRECT_URL='/login/'
DEFAULT_AUTO_FIELD='django.db.models.AutoField'
SESSION_COOKIE_HTTPONLY=True
SESSION_COOKIE_SAMESITE='Lax'
SECURE_CONTENT_TYPE_NOSNIFF=True
X_FRAME_OPTIONS='DENY'
