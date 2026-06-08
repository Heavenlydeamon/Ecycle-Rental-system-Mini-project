from django.shortcuts import get_object_or_404, render, redirect
from django.contrib.auth import authenticate, login, logout
from django.contrib import messages
from .models import *
from django.contrib.auth.decorators import login_required
from django.http import HttpResponseForbidden
from django.utils import timezone
from datetime import datetime, timedelta
from django.urls import reverse
from django.conf import settings
from django.core.cache import cache
import time


@login_required
def edit_profile_view(request):
    if request.method == "POST":
        first_name = request.POST.get("first_name")
        last_name = request.POST.get("last_name")
        phone_number = request.POST.get("phone_number")
        address = request.POST.get("address")
        aadhar_number = request.POST.get("aadhar_number")
        profile_picture = request.FILES.get("profile_picture")

        user = request.user
        user.first_name = first_name
        user.last_name = last_name
        user.phone_number = phone_number
        user.address = address
        if not user.aadhar_verified:
            user.aadhar_number = aadhar_number
        if profile_picture:
            user.profile_picture = profile_picture
        user.save()

        messages.success(request, "Profile updated successfully.")
        return redirect("user_home")

    return render(request, "edit_profile.html", {"user": request.user})


def index(request):
    return render(request, 'index.html')

def register_view(request):
    if request.method == "POST":
        username = request.POST.get("username")
        first_name = request.POST.get("first_name")
        last_name = request.POST.get("last_name")
        email = request.POST.get("email")
        phone_number = request.POST.get("phone_number")
        address = request.POST.get("address")
        password1 = request.POST.get("password1")
        password2 = request.POST.get("password2")

        if not username or not password1 or not password2:
            messages.error(request, "Please fill all required fields.")
            return render(request, "register.html")

        if password1 != password2:
            messages.error(request, "Passwords do not match.")
            return render(request, "register.html")

        if CustomUser.objects.filter(username=username).exists():
            messages.error(request, "Username already exists.")
            return render(request, "register.html")

        user = CustomUser.objects.create_user(
            username=username,
            email=email,
            last_name=last_name,
            first_name=first_name,
            phone_number=phone_number,
            address=address,
            password=password1
        )
        user.save()

        messages.success(request, "Registration successful! You can now log in.")
        return redirect("login")

    return render(request, "register.html")


def login_view(request):
    if request.method == "POST":
        username = request.POST.get("username")
        password = request.POST.get("password")

        if not username or not password:
            messages.error(request, "Please fill in all fields.")
            return render(request, "login.html")

        user = authenticate(request, username=username, password=password)

        if user is not None:
            if not user.is_active:
                messages.error(request, "Your account is inactive. Please contact support.")
                return render(request, "login.html")

            if user.is_staff:
                login(request, user)
                messages.success(request, f"Welcome Admin {user.username}!")
                return redirect("admin_dashboard")  
            else:
                login(request, user)
                messages.success(request, f"Welcome back, {user.username}!")
                return redirect("user_home")
        else:
            messages.error(request, "Invalid username or password.")
            return render(request, "login.html")

    return render(request, "login.html")


def logout_view(request):
    logout(request)
    return redirect("index")

def user_home(request):
    if not request.user.is_authenticated:
        return redirect("login")

    # Reload user from database to get fresh warning_count
    user = CustomUser.objects.get(pk=request.user.pk)

    rentals = Rent.objects.filter(user=user)
    bike = Bike.objects.filter(owner=user)

    return render(request, "user_home.html", {"rentals": rentals, "bike":bike, "warning_count": user.warning_count})


@login_required
def rent_bike_view(request):
    # Get available bikes: exclude owned by user and those with active rentals
    bikes = Bike.objects.exclude(owner=request.user).exclude(rentals__status__in=['Pending', 'Accepted']).order_by('location')

    rented_bike_ids = Rent.objects.filter(user=request.user).values_list('bike_id', flat=True)

    # Recommendation logic
    recommended_bikes = []
    user_rentals = Rent.objects.filter(user=request.user, status__in=['Completed', 'Accepted']).select_related('bike')
    if user_rentals.exists():
        # Get bike types from user's past rentals
        user_bike_types = set(user_rentals.values_list('bike__bike_type', flat=True))
        # Recommend bikes of the same types, excluding already rented, owned, or active
        recommended_bikes = list(Bike.objects.filter(
            bike_type__in=user_bike_types
        ).exclude(
            owner=request.user
        ).exclude(
            rentals__status__in=['Pending', 'Accepted']
        ).exclude(
            id__in=rented_bike_ids
        ).distinct()[:6])  # Limit to 6

    # If no recommendations from history, add top-rated bikes
    if len(recommended_bikes) < 6:
        from django.db.models import Avg
        top_rated = list(Bike.objects.annotate(
            avg_rating=Avg('ratings__rating')
        ).filter(
            avg_rating__gte=4
        ).exclude(
            owner=request.user
        ).exclude(
            rentals__status__in=['Pending', 'Accepted']
        ).exclude(
            id__in=rented_bike_ids
        ).exclude(
            id__in=[b.id for b in recommended_bikes]
        ).order_by('-avg_rating')[:6-len(recommended_bikes)])
        recommended_bikes.extend(top_rated)

    areas_by_location = {}
    for bike in bikes:
        loc = bike.location
        if loc not in areas_by_location:
            areas_by_location[loc] = set()
        areas_by_location[loc].add(bike.area)

    bikes_by_location = {}
    for bike in bikes:
        loc = bike.location
        if loc not in bikes_by_location:
            bikes_by_location[loc] = []
        bikes_by_location[loc].append(bike)

    if request.method == "POST":
        bike_id = request.POST.get("bike_id")
        date = request.POST.get('rental_date')
        start_time = request.POST.get('start_time')
        end_time = request.POST.get('end_time')
        delivery_option = request.POST.get("delivery_option")
        pickup_location = request.POST.get("pickup_location", "")
        delivery_address = request.POST.get("delivery_address", "")

        from datetime import datetime
        start = datetime.strptime(start_time, '%H:%M').time()
        end = datetime.strptime(end_time, '%H:%M').time()

        if end <= start:
            messages.error(request, "End time must be after start time.")
            return redirect("rent_bike")

        # Calculate duration in hours
        start_dt = datetime.combine(datetime.today(), start)
        end_dt = datetime.combine(datetime.today(), end)
        duration_delta = end_dt - start_dt
        duration = duration_delta.seconds // 3600  # hours

        bike = Bike.objects.get(id=bike_id)

        extra_fee = 50 if delivery_option == 'delivery' else 0
        total_price = (bike.price_per_hour * duration) + extra_fee

        # Store rental data in session
        request.session['rental_data'] = {
            'bike_id': bike_id,
            'date': date,
            'start_time': start_time,
            'end_time': end_time,
            'duration': duration,
            'delivery_option': delivery_option,
            'pickup_location': pickup_location,
            'delivery_address': delivery_address,
            'extra_fee': float(extra_fee),
            'total_price': float(total_price),
        }

        rental_date = datetime.strptime(date, '%Y-%m-%d').date()
        today = timezone.now().date()
        if rental_date == today:
            return redirect(reverse('aadhar_verify') + '?instant=True')
        else:
            return redirect("payment")

    return render(request, "rent_bike.html", {"bikes": bikes, "rented_bike_ids": rented_bike_ids, "areas_by_location": areas_by_location, "bikes_by_location": bikes_by_location, "recommended_bikes": recommended_bikes})


@login_required
def payment_view(request):
    rental_data = request.session.get('rental_data')
    if not rental_data:
        return redirect("rent_bike")

    bike = Bike.objects.get(id=rental_data['bike_id'])

    if request.method == "POST":
        # Mock payment processing
        # In real scenario, integrate with payment gateway
        # Here, just create the Rent object

        # All rentals start as pending for admin approval
        status = "Pending"

        Rent.objects.create(
            user=request.user,
            bike=bike,
            date=rental_data['date'],
            start_time=rental_data['start_time'],
            end_time=rental_data['end_time'],
            duration=rental_data['duration'],
            total_price=rental_data['total_price'],
            status=status,
            delivery_option=rental_data['delivery_option'],
            pickup_location=rental_data['pickup_location'],
            delivery_address=rental_data['delivery_address'],
            extra_fee=rental_data['extra_fee'],
            payment_status="Paid"
        )

        # Clear session
        del request.session['rental_data']

        if status == "Accepted":
            messages.success(request, "Payment successful! Your rental has been confirmed.")
        else:
            messages.success(request, "Payment successful! Your rental request has been submitted for approval.")
        return redirect("user_home")

    context = {
        'bike': bike,
        'rental_data': rental_data,
    }
    return render(request, "payment.html", context)


@login_required
def rent_page_view(request):
    # Show bikes owned by the logged-in user
    user_bikes = Bike.objects.filter(owner=request.user)
    return render(request, "rent_page.html", {"user_bikes": user_bikes})
    


@login_required
def register_bike_view(request):
    if request.method == "POST":
        name = request.POST.get("name")
        bike_type = request.POST.get("bike_type")
        location = request.POST.get("location")
        area = request.POST.get("area")
        price_per_hour = request.POST.get("price_per_hour")
        description = request.POST.get("description")
        image = request.FILES.get("image")

        Bike.objects.create(
            name=name,
            bike_type=bike_type,
            location=location,
            area=area,
            price_per_hour=price_per_hour,
            description=description,
            image=image,
            owner=request.user
        )
        return redirect("user_home")

    return render(request, "register_bike.html")


def my_rental(request):
    owner_requests = Rent.objects.filter(bike__owner=request.user)

    my_requests = Rent.objects.filter(user=request.user)

    return render(request, "my_rental.html", {
        "owner_requests": owner_requests,
        "my_requests": my_requests
    })


@login_required
def accept_request(request, rent_id):
    if not request.user.is_staff:
        return HttpResponseForbidden("Access denied.")
    rent = get_object_or_404(Rent, id=rent_id)
    if request.method == "POST" and rent.status == "Pending":
        rent.status = "Accepted"
        rent.save()
        messages.success(request, "Rental request approved.")
    return redirect("manage_rent")

@login_required
def cancel_request(request, rent_id):
    if not request.user.is_staff:
        return HttpResponseForbidden("Access denied.")
    rent = get_object_or_404(Rent, id=rent_id)
    if request.method == "POST" and rent.status == "Pending":
        rent.status = "Rejected"
        rent.save()
        messages.success(request, "Rental request rejected.")
    return redirect("manage_rent")


@login_required
def my_rides_view(request):
    rides = Rent.objects.filter(user=request.user).order_by('-date', '-start_time')
    return render(request, 'my_rides.html', {'rides': rides})


@login_required
def return_bike_view(request, rent_id):
    rent = get_object_or_404(Rent, id=rent_id, user=request.user)
    if rent.status == 'Accepted':
        rent.status = 'Completed'
        rent.save()

        # Notify the owner
        Notification.objects.create(
            user=rent.bike.owner,
            message=f"Your bike '{rent.bike.name}' has been returned by {rent.user.username}."
        )

        messages.success(request, "Bike returned successfully!")
    else:
        messages.error(request, "Cannot return this bike at this time.")
    return redirect('my_rides')


@login_required
def my_bikes_view(request):
    bikes = Bike.objects.filter(owner=request.user)
    return render(request, 'my_bikes.html', {'bikes': bikes})


@login_required
def give_feedback_view(request):

    bikes = Bike.objects.all().exclude(owner=request.user).distinct()

    if request.method == "POST":
        bike_id = request.POST.get("bike_id")
        rating = int(request.POST.get("rating"))
        review = request.POST.get("review")

        bike = get_object_or_404(Bike, id=bike_id)

        rating_obj, created = Rating.objects.update_or_create(
            user=bike.owner,
            given_by=request.user,
            bike=bike,
            defaults={'rating': rating, 'review': review}
        )

        if created:
            messages.success(request, "Feedback submitted successfully!")
        else:
            messages.info(request, "Feedback updated successfully!")

        return redirect("user_home")

    all_feedbacks = Rating.objects.all().order_by('-created_at')
    return render(request, "feedback.html", {"bikes": bikes, "feedbacks": all_feedbacks})


def admin_dashboard_view(request):
    from datetime import datetime, timedelta
    from django.db.models import Count
    from collections import defaultdict

    # Get today's date
    today = datetime.now().date()

    # Daily rentals for the last 30 days
    last_30_days = today - timedelta(days=30)
    daily_rentals = Rent.objects.filter(date__gte=last_30_days).values('date').annotate(count=Count('id')).order_by('date')

    daily_labels = []
    daily_data = []
    for i in range(30):
        day = last_30_days + timedelta(days=i)
        daily_labels.append(day.strftime('%Y-%m-%d'))
        count = next((item['count'] for item in daily_rentals if item['date'] == day), 0)
        daily_data.append(count)

    # Monthly rentals for the last 12 months
    last_12_months = today - timedelta(days=365)
    monthly_rentals = Rent.objects.filter(date__gte=last_12_months).extra(select={'month': "strftime('%%Y-%%m', date)"}).values('month').annotate(count=Count('id')).order_by('month')

    monthly_labels = []
    monthly_data = []
    for i in range(12):
        month_start = (today.replace(day=1) - timedelta(days=i*30)).replace(day=1)
        month_label = month_start.strftime('%Y-%m')
        monthly_labels.insert(0, month_label)
        count = next((item['count'] for item in monthly_rentals if item['month'] == month_label), 0)
        monthly_data.insert(0, count)

    context = {
        'daily_labels': daily_labels,
        'daily_data': daily_data,
        'monthly_labels': monthly_labels,
        'monthly_data': monthly_data,
    }
    return render(request, "admin_dashboard.html", context)


def manage_users_view(request):
    users = CustomUser.objects.filter(is_staff=False) 
    return render(request, "manage_user.html", {"users": users})


def block_user_view(request, user_id):
    user = get_object_or_404(CustomUser, id=user_id, is_staff=False)
    user.is_active = False
    user.save()
    messages.success(request, f"User {user.username} has been blocked.")
    return redirect("manage_users")


from django.contrib.sessions.models import Session
from django.utils.timezone import now

def unblock_user_view(request, user_id):
    user = get_object_or_404(CustomUser, id=user_id, is_staff=False)
    user.is_active = True
    user.warning_count = 0
    user.save()

    # Delete all sessions for the user to force logout
    sessions = Session.objects.filter(expire_date__gte=now())
    for session in sessions:
        data = session.get_decoded()
        if data.get('_auth_user_id') == str(user.id):
            session.delete()

    messages.success(request, f"User {user.username} has been unblocked.")
    return redirect("manage_users")


@login_required
def view_user_view(request, user_id):
    if not request.user.is_staff:
        return HttpResponseForbidden("Access denied.")

    user = get_object_or_404(CustomUser, id=user_id, is_staff=False)
    rentals = Rent.objects.filter(user=user).select_related('bike')
    bikes = Bike.objects.filter(owner=user)
    complaints = Complaint.objects.filter(complained_user=user).select_related('complainant', 'bike')
    feedbacks_given = Rating.objects.filter(given_by=user).select_related('bike', 'user')
    feedbacks_received = Rating.objects.filter(user=user).select_related('bike', 'given_by')

    return render(request, "view_user.html", {
        "viewed_user": user,
        "rentals": rentals,
        "bikes": bikes,
        "complaints": complaints,
        "feedbacks_given": feedbacks_given,
        "feedbacks_received": feedbacks_received
    })

def manage_bikes_view(request):
    bikes = Bike.objects.all().select_related('owner')
    return render(request, "manage_bikes.html", {"bikes": bikes})


def delete_bike_view(request, bike_id):
    bike = get_object_or_404(Bike, id=bike_id)
    bike.delete()
    messages.success(request, "Bike deleted successfully!")
    return redirect("manage_bikes")


@login_required
def view_bike_view(request, bike_id):
    if not request.user.is_staff:
        return HttpResponseForbidden("Access denied.")

    bike = get_object_or_404(Bike, id=bike_id)
    rentals = Rent.objects.filter(bike=bike).select_related('user')
    ratings = Rating.objects.filter(bike=bike).select_related('given_by', 'user')
    service_requests = ServiceRequest.objects.filter(bike=bike).select_related('user')
    complaints = Complaint.objects.filter(bike=bike).select_related('complainant', 'complained_user')

    return render(request, "view_bike.html", {
        "bike": bike,
        "rentals": rentals,
        "ratings": ratings,
        "service_requests": service_requests,
        "complaints": complaints
    })


def manage_rents_view(request):
    rents = Rent.objects.select_related('user', 'bike', 'bike__owner').all()
    return render(request, "manage_rent.html", {"rents": rents})


def manage_feedback_view(request):
    feedbacks = Rating.objects.select_related('bike', 'bike__owner', 'given_by').order_by('-created_at')
    return render(request, "manage_feedback.html", {"feedbacks": feedbacks})


@login_required
def service_request_view(request):
    if request.method == "POST":
        bike_id = request.POST.get("bike_id")
        description = request.POST.get("description")

        if not bike_id or not description:
            messages.error(request, "Please fill all fields.")
            return redirect("service_request")

        bike = get_object_or_404(Bike, id=bike_id)
        # Check if user has rented this bike
        if not Rent.objects.filter(user=request.user, bike=bike).exists():
            messages.error(request, "You can only request service for bikes you have rented.")
            return redirect("service_request")

        ServiceRequest.objects.create(
            user=request.user,
            bike=bike,
            description=description
        )
        messages.success(request, "Service request submitted successfully!")
        return redirect("user_home")

    # Get bikes rented by the user
    rented_bikes = Rent.objects.filter(user=request.user).select_related('bike')
    return render(request, "service_request.html", {"rented_bikes": rented_bikes})


@login_required
def manage_service_requests_view(request):
    if not request.user.is_staff:
        return HttpResponseForbidden("Access denied.")

    requests = ServiceRequest.objects.select_related('user', 'bike').order_by('-created_at')
    return render(request, "manage_service_requests.html", {"requests": requests})


@login_required
def accept_service_request(request, request_id):
    if not request.user.is_staff:
        return HttpResponseForbidden("Access denied.")

    service_request = get_object_or_404(ServiceRequest, id=request_id)
    if request.method == "POST":
        service_request.status = "accepted"
        service_request.save()

        # Notify the bike owner
        Notification.objects.create(
            user=service_request.bike.owner,
            message=f"Your service request for bike '{service_request.bike.name}' has been approved. Description: {service_request.description}"
        )

        messages.success(request, "Service request accepted.")
    return redirect("manage_service_requests")


@login_required
def decline_service_request(request, request_id):
    if not request.user.is_staff:
        return HttpResponseForbidden("Access denied.")

    service_request = get_object_or_404(ServiceRequest, id=request_id)
    if request.method == "POST":
        service_request.status = "declined"
        service_request.save()

        # Notify the bike owner
        Notification.objects.create(
            user=service_request.bike.owner,
            message=f"Your service request for bike '{service_request.bike.name}' has been denied. Description: {service_request.description}"
        )

        messages.success(request, "Service request declined.")
    return redirect("manage_service_requests")


@login_required
def complete_service_request(request, request_id):
    if not request.user.is_staff:
        return HttpResponseForbidden("Access denied.")

    service_request = get_object_or_404(ServiceRequest, id=request_id, status='accepted')
    if request.method == "POST":
        repair_cost = request.POST.get("repair_cost")
        repair_notes = request.POST.get("repair_notes")
        technician = request.POST.get("technician")

        service_request.status = "completed"
        service_request.completed_at = timezone.now()
        service_request.repair_cost = repair_cost
        service_request.repair_notes = repair_notes
        service_request.technician = technician
        service_request.save()

        # Notify the bike owner
        Notification.objects.create(
            user=service_request.bike.owner,
            message=f"Service request for bike '{service_request.bike.name}' has been completed. Cost: {repair_cost}, Technician: {technician}"
        )

        messages.success(request, "Service request completed.")
        return redirect("manage_service_requests")

    return render(request, "complete_service_request.html", {"service_request": service_request})


@login_required
def complaint_view(request):
    if request.method == "POST":
        bike_id = request.POST.get("bike_id")
        renter_id = request.POST.get("renter_id")
        description = request.POST.get("description")

        if not bike_id or not renter_id or not description:
            messages.error(request, "Please fill all fields.")
            return redirect("complaint")

        bike = get_object_or_404(Bike, id=bike_id, owner=request.user)
        renter = get_object_or_404(CustomUser, id=renter_id)

        # Check if renter has rented this bike
        if not Rent.objects.filter(user=renter, bike=bike).exists():
            messages.error(request, "This user has not rented your bike.")
            return redirect("complaint")

        Complaint.objects.create(
            complainant=request.user,
            complained_user=renter,
            bike=bike,
            description=description
        )

        # Check count of complaints from this complainant to this user
        count = Complaint.objects.filter(complainant=request.user, complained_user=renter).count()

        if count == 1:
            renter.warning_count += 1
            renter.save()
            messages.success(request, "Complaint filed. Warning sent to the user.")
        elif count >= 2:
            renter.is_active = False
            renter.warning_count += 1
            renter.save()
            messages.success(request, "Complaint filed. User has been blocked due to repeated complaints.")

        return redirect("user_home")

    # GET
    user_bikes = Bike.objects.filter(owner=request.user)
    bike_renters = {}
    for bike in user_bikes:
        renters_ids = Rent.objects.filter(bike=bike).values_list('user', flat=True).distinct()
        bike_renters[bike.id] = CustomUser.objects.filter(id__in=renters_ids)

    # Prepare JSON for JS
    import json
    bike_renters_json = {}
    for bike_id, renters in bike_renters.items():
        bike_renters_json[str(bike_id)] = list(renters.values('id', 'username'))

    return render(request, "complaint.html", {"bike_renters_json": json.dumps(bike_renters_json), "user_bikes": user_bikes})


@login_required
def manage_complaints_view(request):
    if not request.user.is_staff:
        return HttpResponseForbidden("Access denied.")

    complaints = Complaint.objects.select_related('complainant', 'complained_user', 'bike').order_by('-created_at')
    return render(request, "manage_complaints.html", {"complaints": complaints})


@login_required
def request_removal(request):
    if request.method == "POST":
        bike_id = request.POST.get("bike_id")
        reason = request.POST.get("reason")
        removal_date = request.POST.get("removal_date")

        if not bike_id or not reason or not removal_date:
            messages.error(request, "Please fill all fields.")
            return redirect("request_removal")

        bike = get_object_or_404(Bike, id=bike_id, owner=request.user)
        RemovalRequest.objects.create(bike=bike, user=request.user, reason=reason, removal_date=removal_date)
        messages.success(request, "Removal request submitted to admin.")
        return redirect("my_bikes")

    user_bikes = Bike.objects.filter(owner=request.user)
    return render(request, "request_removal.html", {"user_bikes": user_bikes})


@login_required
def manage_removal_requests(request):
    if not request.user.is_staff:
        return HttpResponseForbidden("Access denied.")

    requests = RemovalRequest.objects.select_related('bike', 'user').order_by('-created_at')
    return render(request, "manage_removal_requests.html", {"requests": requests})


@login_required
def approve_removal(request, request_id):
    if not request.user.is_staff:
        return HttpResponseForbidden("Access denied.")

    removal_request = get_object_or_404(RemovalRequest, id=request_id)
    if request.method == "POST":
        # Cancel all pending/accepted rents for the bike
        Rent.objects.filter(bike=removal_request.bike, status__in=['Pending', 'Accepted']).update(status='Cancelled')
        removal_request.status = 'approved'
        removal_request.save()
        messages.success(request, "Removal approved. All active rentals for the bike have been cancelled.")
    return redirect("manage_removal_requests")


@login_required
def deny_removal(request, request_id):
    if not request.user.is_staff:
        return HttpResponseForbidden("Access denied.")

    removal_request = get_object_or_404(RemovalRequest, id=request_id)
    if request.method == "POST":
        removal_request.status = 'denied'
        removal_request.save()
        messages.success(request, "Removal denied.")
    return redirect("manage_removal_requests")


@login_required
def manage_notifications_view(request):
    if not request.user.is_staff:
        return HttpResponseForbidden("Access denied.")

    notifications = Notification.objects.select_related('user').order_by('-created_at')
    return render(request, "manage_notifications.html", {"notifications": notifications})



