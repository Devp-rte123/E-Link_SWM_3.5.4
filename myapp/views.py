# ...existing code...
from django.shortcuts import render, redirect,get_object_or_404
from django.views.decorators.cache import never_cache
from datetime import date
from django.contrib import messages
from django.utils.timezone import now

from django.http import JsonResponse
from django.db import transaction

from .models import (
    MUser, MLocation, MSubLocation, MEquipment, MEquipmentType,
    MState, TUserLocation, TEquipmentLocation,TFetchedValuesByEquipmentId
)
# import matplotlib
# matplotlib.use('Agg')  # Use a non-GUI backend
# import matplotlib.pyplot as plt
from datetime import timedelta
from django.utils import timezone
from datetime import timedelta
from django.core.exceptions import ValidationError





# -------------------- HELPERS --------------------
def _is_ajax(req):
    return req.META.get('HTTP_X_REQUESTED_WITH') == 'XMLHttpRequest' or getattr(req, 'is_ajax', lambda: False)()

# -------------------- HOME / LOGIN --------------------
@never_cache
def HomePage(request):
    if request.method == 'GET':
        request.session.flush()
        return render(request, 'home.html')

    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        error_message = "Username or Password is incorrect. Please Try Again."

        user = MUser.objects.filter(user_name=username).first()
        if user and user.user_password == password:
            request.session.flush()
            request.session['user_id'] = user.user_id
            request.session['username'] = user.user_name
            request.session.set_expiry(0)

            if user.role_id == 2:
                return redirect('map')
            else:
                return redirect('OpForm')
        return render(request, 'home.html', {'error_message': error_message})

    return render(request, 'home.html')


# -------------------- OPERATOR FORM --------------------
@never_cache
def OpForm(request):
    username = request.session.get('username')
    if not username:
        return redirect('Home')

    locations = MLocation.objects.all()
    sub_locations = MSubLocation.objects.all()
    user = MUser.objects.filter(user_name=username).first()

    if request.method == 'POST':
        emailid = request.POST.get('emailid')
        firstn = request.POST.get('firstn')
        lastn = request.POST.get('lastn')
        gender = request.POST.get('gender')
        mobno = request.POST.get('mobno')
        alter_mobno = request.POST.get('alter_mobno')
        sub_loc_list = request.POST.getlist('sub_location[]')
        password = request.POST.get('password')
        usern = request.POST.get('usern')
        roleid = request.POST.get('roleid')
        locationid = request.POST.get('location')
        sublocationid = sub_loc_list[0] if sub_loc_list else None

        new_user = MUser(
            email_id=emailid,
            primary_mobile_number=mobno,
            secondary_mobile_number=alter_mobno,
            user_name=usern,
            gender=gender,
            created_date=date.today(),
            created_by=user.user_id if user else 1,
            role_id=roleid,
            first_name=firstn,
            last_name=lastn,
            location_id=locationid,
            sub_location_id=sublocationid,
            user_address_1='Maharashtra',
            user_password=password,
        )
        new_user.save()

        for sub_loc_id in set(sub_loc_list):
            TUserLocation.objects.create(
                user_id=new_user.user_id,
                sub_location_id=sub_loc_id,
                is_deleted=False,
                created_date=date.today(),
                created_by=user.user_id if user else 1,
            )

    last_user = MUser.objects.order_by('-user_id').first()
    next_id = (last_user.user_id + 1) if last_user else 1

    return render(request, 'op_form.html', {
        'username': username,
        'locations': locations,
        'sub_locations': sub_locations,
        'next_id': next_id,
    })


# -------------------- CHECK USERNAME --------------------
def check_username(request):
    username = request.GET.get('username', '')
    if username:
        exists = MUser.objects.filter(user_name__iexact=username).exists()
        if exists:
            return JsonResponse({'valid': False, 'message': 'Username already exists!'})
        return JsonResponse({'valid': True, 'message': 'Username is available.'})
    return JsonResponse({'valid': False, 'message': 'Please enter a username.'})


# -------------------- LOGOUT --------------------
@never_cache
def logout_view(request):
    request.session.flush()
    return redirect('Home')


# -------------------- LOCATIONS --------------------
@never_cache
def locations_view(request):
    username = request.session.get('username')
    if not username:
        return redirect('Home')

    user = MUser.objects.filter(user_name=username).first()
    states = MState.objects.all()
    
    # Determine next location ID
    next_id = (MLocation.objects.order_by('-location_id').first().location_id + 1) if MLocation.objects.exists() else 1

    if request.method == 'POST':
        state = request.POST.get('state')
        location_name = request.POST.get('location', '').strip()

        # Validation
        if not location_name:
            messages.error(request, "Location name cannot be empty.")
        elif MLocation.objects.filter(location_name__iexact=location_name, state_id=state, is_deleted=False).exists():
            messages.error(request, "❌ This location already exists in the selected state!")
        else:
            MLocation.objects.create(
                location_name=location_name,
                is_deleted=False,
                created_date=date.today(),
                created_by=user.user_id if user else 1,
                state_id=state
            )
            messages.success(request, "✅ Location added successfully!")
            return redirect('locations')

    return render(request, 'locations.html', {
        'username': username,
        'states': states,
        'next_id': next_id,
        'messages': messages.get_messages(request)
    })
#-------------------- Get All Location Button--------------------
def get_locations(request):
    """Return JSON data for locations table"""
    locations = MLocation.objects.filter(is_deleted=False).values(
        'location_id', 'location_name', 'created_date'
    )
    return JsonResponse({'data': list(locations)})
#--------------------view sub locations --------------------
def get_sub_locations(request):
    """Returns sub locations for AJAX table display"""
    sub_locations = MSubLocation.objects.filter(is_deleted=False).values(
        'sub_location_id', 'sub_location_name', 'created_date'
    )
    return JsonResponse({'data': list(sub_locations)})
# -------------------- SUB LOCATIONS --------------------
@never_cache
def sub_location_details_view(request):
    username = request.session.get('username')
    if not username:
        return redirect('Home')

    user = MUser.objects.filter(user_name=username).first()
    locations = MLocation.objects.all()

    if request.method == 'POST':
        sub_loc = request.POST.get('sub-location')
        location_id = request.POST.get('location')
        lat = request.POST.get('latitude')
        lng = request.POST.get('longitude')

        try:
            # Validate latitude
            if not lat or lat.strip() == "":
                raise ValidationError("Latitude is required and must be a number.")

            # Validate longitude
            if not lng or lng.strip() == "":
                raise ValidationError("Longitude is required and must be a number.")

            # Convert to decimal/float safely
            lat = float(lat)
            lng = float(lng)

            # Create record
            MSubLocation.objects.create(
                sub_location_name=sub_loc,
                location_id=location_id,
                is_deleted=False,
                created_date=date.today(),
                created_by=user.user_id if user else 1,
                s_loc_latitude=lat,
                s_loc_longitude=lng,
            )

            messages.success(request, "Sub-location added successfully!")
            return redirect('sub_locations')

        except ValidationError as ve:
            messages.error(request, "Validation Error: " + str(ve))

        except Exception as e:
            messages.error(request, "Error: " + str(e))

    sub_locations = MSubLocation.objects.all()
    return render(request, 'sub_location.html', {
        'username': username,
        'ls': locations,
        'sls': sub_locations,
    })


# -------------------- EQUIPMENT --------------------
@never_cache
def equipment_view(request):
    username = request.session.get('username')
    if not username:
        return redirect('Home')

    user = MUser.objects.filter(user_name=username).first()
    equipment_types = MEquipmentType.objects.all()

    if request.method == 'POST':
        equipment_name = request.POST.get('equipment_name')
        equipment_type_id = request.POST.get('equipment_type_id')

        MEquipment.objects.create(
            equipment_name=equipment_name,
            equipment_type_id=equipment_type_id,
            is_deleted=False,
            created_date=date.today(),
            created_by=user.user_id if user else 1,
        )
        return redirect('equipments')

    equipments = MEquipment.objects.all()
    next_id = (equipments.order_by('-equipment_id').first().equipment_id + 1) if equipments.exists() else 1

    return render(request, 'equipments.html', {
        'username': username,
        'ets': equipment_types,
        'next_id': next_id,
    })


# -------------------- CHANGE PASSWORD --------------------
@never_cache
def ChangePassword(request):
    username = request.session.get('username')
    if not username:
        return redirect('Home')

    user = MUser.objects.filter(user_name=username).first()

    if request.method == 'POST':
        old = request.POST.get('ogpassword')
        new = request.POST.get('newpassword')
        conf = request.POST.get('confnewpassword')

        if user and user.user_password == old:
            if new == conf and old != new:
                user.user_password = new
                user.save()
                return render(request, 'changepassword.html', {
                    'username': username,
                    'message': 'Password changed successfully!'
                })
            return render(request, 'changepassword.html', {
                'username': username,
                'error': 'Passwords do not match or same as old password.'
            })
        return render(request, 'changepassword.html', {
            'username': username,
            'error': 'Old password is incorrect.'
        })

    return render(request, 'changepassword.html', {'username': username})


# -------------------- EQUIPMENT LOCATION --------------------
@never_cache
def EquipmentLocation(request):
    username = request.session.get('username')
    if not username:
        return redirect('Home')

    user = MUser.objects.filter(user_name=username).first()
    locations = MLocation.objects.all()
    sub_locations = MSubLocation.objects.all()
    equipments = MEquipment.objects.all()

    if request.method == 'POST':
        sub_location_id = request.POST.get('sub_location')
        equipment_ids = request.POST.getlist('equipment_type_id[]')
        mfg_details = request.POST.getlist('mfg_details[]')
        model_numbers = request.POST.getlist('modelno[]')
        serial_numbers = request.POST.getlist('serialno[]')
        latitudes = request.POST.getlist('latitude[]')
        longitudes = request.POST.getlist('longitude[]')

        for i in range(len(equipment_ids)):
            TEquipmentLocation.objects.create(
                equipment_id=equipment_ids[i],
                sub_location_id=sub_location_id,
                is_deleted=False,
                created_date=date.today(),
                created_by=user.user_id if user else 1,
                manufacturer_name=mfg_details[i],
                model_number=model_numbers[i],
                serial_number=serial_numbers[i],
                equip_latitude=latitudes[i],
                equip_longitude=longitudes[i],
            )
        return redirect('equipmentlocation')

    return render(request, 'equipmentlocation.html', {
        'username': username,
        'locations': locations,
        'sub_locations': sub_locations,
        'es': equipments,
    })


# -------------------- EQUIPMENT TYPE --------------------
@never_cache

def EquipmentType(request):
    username = request.session.get('username')
    if not username:
        return redirect('Home')

    user = MUser.objects.filter(user_name=username).first()
    types = MEquipmentType.objects.all()
    next_id = len(types) + 1

    if request.method == 'POST':
        etd = request.POST.get('equipment_type_name', '').strip()

        if not etd:
            messages.error(request, "Equipment Type Name cannot be empty.")
        elif MEquipmentType.objects.filter(equipment_type_description__iexact=etd).exists():
            messages.error(request, "❌ Equipment Type already exists!")
        else:
            MEquipmentType.objects.create(
                equipment_type_description=etd,
                created_date=date.today(),
                created_by=user.user_id if user else 1
            )
            messages.success(request, "✅ Equipment Type added successfully!")
            return redirect('equipmenttype')

    return render(request, 'equipmenttype.html', {
        'username': username,
        'next_id': next_id,
        'messages': messages.get_messages(request)
    })


# -------------------- ACCOUNT DETAILS --------------------
@never_cache
def AccountDetails(request):
    username = request.session.get('username')
    if not username:
        return redirect('Home')

    user = MUser.objects.filter(user_name=username).first()
    loc = MLocation.objects.filter(location_id=user.location_id).first() if user else None
    user_locations = TUserLocation.objects.filter(user_id=user.user_id) if user else []
    sub_locs = MSubLocation.objects.filter(
        sub_location_id__in=[u.sub_location_id for u in user_locations]
    )

    return render(request, 'myaccount.html', {
        'username': username,
        'user_id': user,
        'loc': loc,
        'sls': sub_locs,
    })


# -------------------- MAP --------------------
def MapView(request):
    locations = MLocation.objects.all()
    sublocations = MSubLocation.objects.all()
    context = {
        'ls': locations,
        'sls': sublocations,
        'avsl': list(sublocations.values_list('sub_location_id', flat=True)),  # allowed ones
        'equiploc': TEquipmentLocation.objects.all(),
        'equip': MEquipment.objects.all(),
        # 'timestamp': int(time.time()),
    }
    return render(request, 'map.html', context)


@never_cache


def charts(request):
    username = request.session.get("username")
    if not username:
        return redirect("Home")

    lat = request.GET.get("lat")
    lng = request.GET.get("lng")
    name = request.GET.get("name")

    sub_locations = MSubLocation.objects.filter(is_deleted=False)

    # Get latest live data for this location without f-string
    live_data = None
    if lat and lng:
        sublocs_data = get_sublocations_data()
        for data in sublocs_data:
            if round(data["lat"], 4) == round(float(lat), 4) and round(data["lng"], 4) == round(float(lng), 4):
                live_data = data
                break

        print("Matched live_data: %s" % (live_data,))

    context = {
        "username": username,
        "sub_locations": sub_locations,
        "live_data": live_data,
        "lat": lat,
        "lng": lng,
        "name": name,
    }
    return render(request, "charts.html", context)


def live_data(request):
    lat = request.GET.get("lat")
    lng = request.GET.get("lng")
    sublocs_data = get_sublocations_data()
    live = {}
    for loc in sublocs_data:
        if abs(loc["lat"] - float(lat)) < 0.001 and abs(loc["lng"] - float(lng)) < 0.001:
            live = loc
            break
    return JsonResponse(live)



def get_sublocations_data():
    cutoff_time = timezone.now() - timedelta(hours=1)  # last 1 hour
    queryset = TFetchedValuesByEquipmentId.objects.filter(
        is_deleted=False,
        timestamp__gte=cutoff_time
    ).order_by('-timestamp')

    sublocs = MSubLocation.objects.filter(is_deleted=False)
    # print(cutoff_time)
    # Map sublocation_id to sublocation details
    location_data = {}
    for subloc in sublocs:
        location_data[subloc.sub_location_id] = {
            "lat": float(subloc.s_loc_latitude or 0),
            "lng": float(subloc.s_loc_longitude or 0),
            "name": subloc.sub_location_name,
            "table": {
                "incoming": {"instant": 0, "today": 0, "total": 0, "pressure": 0},
                "outgoing": {"instant": 0, "today": 0, "total": 0, "pressure": 0}
            },
            "overlay": {"fm1": 0, "pt1": 0, "fm2": 0, "pt2": 0, "uls": 0},
            "latest_timestamp": None
        }
    
    # Update sublocation data from fetched values
    for record in queryset:
        # Map the record to sublocation
        subloc = location_data.get(record.map_id)  # or equipment_id if map_id not correct
        if not subloc:
            continue

        val = record.fetched_value or 0

        if record.type_id == 1:
            if record.parameter_id == 1: subloc["table"]["incoming"]["instant"] = val
            elif record.parameter_id == 2: subloc["table"]["incoming"]["today"] = val
            elif record.parameter_id == 3: subloc["table"]["incoming"]["total"] = val
            subloc["overlay"]["fm1"] = val
            print(val)
        elif record.type_id == 2:
            if record.parameter_id == 1: subloc["table"]["outgoing"]["instant"] = val
            elif record.parameter_id == 2: subloc["table"]["outgoing"]["today"] = val
            elif record.parameter_id == 3: subloc["table"]["outgoing"]["total"] = val
            subloc["overlay"]["fm2"] = val
        elif record.type_id == 3:
            subloc["table"]["incoming"]["pressure"] = val
            subloc["overlay"]["pt1"] = val
        elif record.type_id == 4:
            subloc["table"]["outgoing"]["pressure"] = val
            subloc["overlay"]["pt2"] = val
        elif record.type_id == 5:
            subloc["overlay"]["uls"] = val
            # print(val)

        subloc["latest_timestamp"] = record.timestamp

    return list(location_data.values())




def add_edit_op(request):
    """
    Render operator list page. Provide locations so the Location <select> is populated.
    """
    username = request.session.get('username')
    if not username:
        return redirect('Home')

    locations = MLocation.objects.all()
    # optional: pass sub_locations list if you want client to have them (JS can also fetch)
    sub_locations = MSubLocation.objects.all()

    return render(request, 'add_edit_op.html', {
        'username': username,
        'locations': locations,
        'sub_locations': sub_locations,
    })


def get_all_users(request):
    """Return all users (exclude only is_deleted=True) with location & sub-location names."""
    try:
        users_qs = MUser.objects.all()
        if hasattr(MUser, 'is_deleted'):
            users_qs = users_qs.exclude(is_deleted=True)

        user_ids = list(users_qs.values_list('user_id', flat=True))
        location_ids = [l for l in users_qs.values_list('location_id', flat=True) if l is not None]

        loc_map = {}
        if location_ids:
            loc_map = dict(MLocation.objects.filter(location_id__in=location_ids).values_list('location_id', 'location_name'))

        tu_qs = TUserLocation.objects.filter(user_id__in=user_ids)
        if hasattr(TUserLocation, 'is_deleted'):
            tu_qs = tu_qs.exclude(is_deleted=True)

        tu_rows = list(tu_qs.values_list('user_id', 'sub_location_id'))
        sub_ids = {sid for _, sid in tu_rows if sid is not None}

        sub_map = {}
        if sub_ids:
            sub_map = dict(MSubLocation.objects.filter(sub_location_id__in=sub_ids).values_list('sub_location_id', 'sub_location_name'))

        subs_by_user = {}
        for uid, sid in tu_rows:
            subs_by_user.setdefault(uid, []).append(sub_map.get(sid, ''))

        users = []
        for u in users_qs:
            uid = u.user_id
            users.append({
                'user_id': uid,
                'role_id': getattr(u, 'role_id', '') or '',
                'email': getattr(u, 'email_id', '') or '',
                'first_name': getattr(u, 'first_name', '') or '',
                'last_name': getattr(u, 'last_name', '') or '',
                'mobile': getattr(u, 'primary_mobile_number', '') or '',
                'gender': getattr(u, 'gender', '') or '',
                'sub_location': ', '.join([s for s in subs_by_user.get(uid, []) if s]),
                'location': loc_map.get(getattr(u, 'location_id', None), '') or '',
            })

        return JsonResponse({'users': users, 'total': len(users)})

    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)
def add_edit_op_ajax(request):
    """Return operators filtered by location, sub-location, or operator id."""
    try:
        location = request.GET.get('location', '').strip()
        sub_location = request.GET.get('sub_location', '').strip()
        search_id = request.GET.get('search_id', '').strip()

        users_qs = MUser.objects.all()
        users_qs = users_qs.order_by('user_id')
        if hasattr(MUser, 'is_deleted'):
            users_qs = users_qs.exclude(is_deleted=True)

        # Filter by location if provided
        if location:
            try:
                users_qs = users_qs.filter(location_id=int(location))
            except ValueError:
                users_qs = users_qs.filter(location_id=location)

        # Filter by operator id (search id)
        if search_id:
            try:
                users_qs = users_qs.filter(user_id=int(search_id))
            except ValueError:
                users_qs = users_qs.filter(user_name__icontains=search_id)

        # Get user IDs for sub-location filtering
        user_ids = list(users_qs.values_list('user_id', flat=True))

        # Build TUserLocation mapping
        tu_qs = TUserLocation.objects.filter(user_id__in=user_ids)
        if hasattr(TUserLocation, 'is_deleted'):
            tu_qs = tu_qs.exclude(is_deleted=True)

        if sub_location:
            tu_qs = tu_qs.filter(sub_location_id=sub_location)

        tu_rows = list(tu_qs.values_list('user_id', 'sub_location_id'))
        filtered_user_ids = {uid for uid, _ in tu_rows}

        # If sub_location filter was applied, restrict users
        if sub_location:
            users_qs = users_qs.filter(user_id__in=filtered_user_ids)

        # Fetch all sub-locations and locations for mapping
        location_ids = [l for l in users_qs.values_list('location_id', flat=True) if l is not None]
        sub_ids = {sid for _, sid in tu_rows if sid is not None}

        loc_map = {}
        if location_ids:
            loc_map = dict(MLocation.objects.filter(location_id__in=location_ids)
                           .values_list('location_id', 'location_name'))

        sub_map = {}
        if sub_ids:
            sub_map = dict(MSubLocation.objects.filter(sub_location_id__in=sub_ids)
                           .values_list('sub_location_id', 'sub_location_name'))

        # Build sub-locations per user
        subs_by_user = {}
        for uid, sid in tu_rows:
            subs_by_user.setdefault(uid, []).append(sub_map.get(sid, ''))

        # Build response
        operators = []
        for u in users_qs:
            uid = u.user_id
            operators.append({
                'user_id': uid,
                'role_id': getattr(u, 'role_id', '') or '',
                'email': getattr(u, 'email_id', '') or '',
                'first_name': getattr(u, 'first_name', '') or '',
                'last_name': getattr(u, 'last_name', '') or '',
                'mobile': getattr(u, 'primary_mobile_number', '') or '',
                'gender': getattr(u, 'gender', '') or '',
                'sub_location': ', '.join([s for s in subs_by_user.get(uid, []) if s]),
                'location': loc_map.get(getattr(u, 'location_id', None), '') or '',
            })

        return JsonResponse({'operators': operators, 'total': len(operators)})

    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)

    
#-------------------- Get Sub Locations AJAX Add_Edit.html--------------------


def get_sublocations_ajax(request):
    location_id = request.GET.get('location')
    if not location_id:
        return JsonResponse({"sub_locations": []})

    sub_locations = MSubLocation.objects.filter(
        location_id=location_id, is_deleted=False
    ).order_by('sub_location_name')

    data = [
        {
            "id": sl.sub_location_id,  # simplified key for JS
            "name": sl.sub_location_name
        }
        for sl in sub_locations
    ]
    return JsonResponse({"sub_locations": data})



@never_cache
def op_edit(request):



     # if AJAX GET -> return operator data as JSON for inline edit
    if request.method == 'GET' and request.META.get('HTTP_X_REQUESTED_WITH') == 'XMLHttpRequest':
        op_id = request.GET.get('id')
        op = MUser.objects.filter(user_id=op_id).first()
        if not op:
            return JsonResponse({'error': 'Operator not found'}, status=404)

        # assigned sub-locations
        assigned = list(TUserLocation.objects.filter(user_id=op.user_id, is_deleted=False)
                        .values_list('sub_location_id', flat=True))

        location_name = ''
        if getattr(op, 'location_id', None):
            loc = MLocation.objects.filter(location_id=op.location_id).first()
            location_name = loc.location_name if loc else ''

        return JsonResponse({
            'user_id': op.user_id,
            'first_name': op.first_name,
            'last_name': op.last_name,
            'mobile': getattr(op, 'primary_mobile_number', ''),
            'gender': getattr(op, 'gender', ''),
            'location_id': getattr(op, 'location_id', ''),
            'location_name': location_name,
            'assigned_sub_ids': assigned,
        })
    """Reuse op_form.html for editing an existing operator (do NOT allow username change; password optional)."""
    username = request.session.get('username')
    if not username:
        return redirect('Home')

    editor = MUser.objects.filter(user_name=username).first()

    # expect id param for GET, and user_id hidden field for POST
    if request.method == 'GET':
        op_id = request.GET.get('id')
        if not op_id:
            messages.error(request, "Operator id missing.")
            return redirect('add_edit_op')
        op = MUser.objects.filter(user_id=op_id).first()
        if not op:
            messages.error(request, "Operator not found.")
            return redirect('add_edit_op')

        locations = MLocation.objects.all()
        
        sub_locations = MSubLocation.objects.filter(location_id=op.location_id) if op.location_id else MSubLocation.objects.none()
        sub_locations = MSubLocation.objects.all()
        assigned_sub_ids = list(TUserLocation.objects.filter(user_id=op.user_id, is_deleted=False).values_list('sub_location_id', flat=True))

        return render(request, 'op_form.html', {
            'is_edit': True,
            'operator': op,
            'locations': locations,
            'sub_locations': sub_locations,
            'assigned_sub_ids': assigned_sub_ids,
            'next_id': op.user_id,
        })

    # POST -> update existing operator
    if request.method == 'POST':
        op_id = request.POST.get('user_id') or request.POST.get('user_id_hidden')
        if not op_id:
            messages.error(request, "Operator id missing.")
            return redirect('add_edit_op')
        op = MUser.objects.filter(user_id=op_id).first()
        if not op:
            messages.error(request, "Operator not found.")
            return redirect('add_edit_op')

        # read editable fields
        op.role_id = request.POST.get('roleid') or op.role_id
        op.email_id = request.POST.get('emailid') or op.email_id
        op.first_name = request.POST.get('firstn') or op.first_name
        op.last_name = request.POST.get('lastn') or op.last_name
        op.gender = request.POST.get('gender') or op.gender
        op.primary_mobile_number = request.POST.get('mobno') or op.primary_mobile_number
        locationid = request.POST.get('location')
        op.location_id = locationid if locationid != '' else op.location_id

        # password: only update if non-empty (leave blank to keep)
        newpass = request.POST.get('password')
        if newpass:
            op.user_password = newpass

        op.save()

        # update sub-locations
        sub_loc_list = request.POST.getlist('sub_location[]') or request.POST.getlist('sub_location')
        with transaction.atomic():
            # mark old relations deleted
            TUserLocation.objects.filter(user_id=op.user_id).update(is_deleted=True)
            for sid in set(sub_loc_list):
                if not sid:
                    continue
                try:
                    sid_val = int(sid)
                except (ValueError, TypeError):
                    sid_val = sid
                TUserLocation.objects.create(
                    user_id=op.user_id,
                    sub_location_id=sid_val,
                    is_deleted=False,
                    created_date=date.today(),
                    created_by=editor.user_id if editor else None
                )

        messages.success(request, "Operator updated.")
        return redirect('add_edit_op')
    



#-------------------- Panvel.Html--------------------

# def panvel_view(request):
#     username = request.session.get('username')
#     if not username:
#         return redirect('Home')
    
    
    
    return render(request, 'panvel.html')
#-------------------- matplotlib--------------------



