"""jal URL Configuration

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/2.2/topics/http/urls/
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
from django.contrib import admin
from django.urls import path
from myapp import views

urlpatterns = [
    path('admin/', admin.site.urls),
    path('',views.HomePage, name = 'Home'),
    path('opform/',views.OpForm,name = 'OpForm'),
    path('logout/',views.logout_view, name = 'Log_out'),
    path('locations/',views.locations_view,name = 'locations'),
    path('sub_location/',views.sub_location_details_view,name = 'sub_locations'),
    path('equipments/',views.equipment_view,name = 'equipments'),
    path('changepassword/',views.ChangePassword, name = 'changepassword'),
    path('equipmentlocation/',views.EquipmentLocation,name = 'equipmentlocation'),
    path('equipmenttype/',views.EquipmentType,name = 'equipmenttype'),
    path('accountdetails/',views.AccountDetails,name = 'accountdetails'),
    path('map/',views.MapView,name = 'map'),
    #added
    path('check-username/', views.check_username, name='check_username'),
    path('charts/', views.charts, name='charts'),
    path('add_edit_op/', views.add_edit_op, name='add_edit_op'),
    path('add_edit_op_ajax/', views.add_edit_op_ajax, name='add_edit_op_ajax'),
    path('api/get_all_users/', views.get_all_users, name='get_all_users'),
    path('op_edit/', views.op_edit, name='op_edit'),
    
    path('get_sub_locations/', views.get_sub_locations, name='get_sub_locations'),
    path('get_locations/', views.get_locations, name='get_locations'),
    path('get_sublocations_ajax/', views.get_sublocations_ajax, name='get_sublocations_ajax'),
    # path('panvel/', views.panvel_view, name='panvel'),
    path('charts/live-data/', views.live_data, name='live_data'),
    # path('edit_update/', views.edit_update, name='edit_update'),
    
]

