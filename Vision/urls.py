"""
URL configuration for vision project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django.views.generic import RedirectView

urlpatterns = [
    # Redirect old Django admin URLs to custom admin
    path('admin/', RedirectView.as_view(pattern_name='admin_login', permanent=False)),
    path('admin/login/', RedirectView.as_view(pattern_name='admin_login', permanent=False)),
    
    # All custom URLs including custom admin system
    path('', include('home.urls'))
]+ static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT) # serving media files during development
