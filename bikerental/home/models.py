from django.db import models
from django.contrib.auth.models import AbstractUser
from django.utils import timezone

class CustomUser(AbstractUser):
    phone_number = models.CharField(max_length=15, blank=True, null=True)
    address = models.TextField(blank=True, null=True)
    profile_picture = models.ImageField(upload_to='profile_pictures/', blank=True, null=True)
    warning_count = models.IntegerField(default=0)
    aadhar_number = models.CharField(max_length=12, blank=True, null=True)
    aadhar_verified = models.BooleanField(default=False)


    def __str__(self):
        return self.username



class Bike(models.Model):
    owner = models.ForeignKey(CustomUser, on_delete=models.CASCADE, null=True)
    name = models.CharField(max_length=100)
    bike_type = models.CharField(max_length=20)
    location = models.CharField(max_length=200)
    area = models.CharField(max_length=200, blank=True)
    price_per_hour = models.DecimalField(max_digits=6, decimal_places=2)
    description = models.TextField(blank=True)
    image = models.ImageField(upload_to='bike_images/', blank=True, null=True)


    def __str__(self):
        return f"{self.name} ({self.bike_type})"



class Rent(models.Model):
    DELIVERY_CHOICES = [
        ('pickup', 'Pick Up'),
        ('delivery', 'Delivery'),
    ]

    STATUS_CHOICES = [
        ('Pending', 'Pending'),
        ('Accepted', 'Accepted'),
        ('Completed', 'Completed'),
        ('Rejected', 'Rejected'),
        ('Cancelled', 'Cancelled'),
    ]

    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name='rentals')
    bike = models.ForeignKey(Bike, on_delete=models.CASCADE, related_name='rentals')
    date = models.DateField(null=True)
    start_time = models.TimeField(null=True)
    end_time = models.TimeField(null=True)
    duration = models.IntegerField(null=True)
    total_price = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='Pending')
    delivery_option = models.CharField(max_length=10, choices=DELIVERY_CHOICES, default='pickup')
    pickup_location = models.CharField(max_length=100, blank=True, null=True)
    delivery_address = models.TextField(blank=True, null=True)
    extra_fee = models.DecimalField(max_digits=6, decimal_places=2, default=0)
    payment_status = models.CharField(max_length=20, default='pending')

    def __str__(self):
        return f"{self.user.username} - {self.bike.name} ({self.status})"



class Rating(models.Model):
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name='ratings')
    given_by = models.ForeignKey(CustomUser, on_delete=models.CASCADE, null=True)
    bike = models.ForeignKey(Bike, on_delete=models.CASCADE, related_name='ratings')
    rating = models.PositiveSmallIntegerField(default=5)
    review = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('user', 'bike')

    def __str__(self):
        return f"{self.user.username} - {self.bike.name} ({self.rating})"


class ServiceRequest(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('accepted', 'Accepted'),
        ('declined', 'Declined'),
        ('completed', 'Completed'),
    ]

    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name='service_requests')
    bike = models.ForeignKey(Bike, on_delete=models.CASCADE, related_name='service_requests')
    description = models.TextField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    repair_cost = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    repair_notes = models.TextField(blank=True, null=True)
    technician = models.CharField(max_length=100, blank=True, null=True)

    def __str__(self):
        return f"{self.user.username} - {self.bike.name} - {self.status}"


class Complaint(models.Model):
    complainant = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name='complaints_made')
    complained_user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name='complaints_received')
    bike = models.ForeignKey(Bike, on_delete=models.CASCADE, related_name='complaints')
    description = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.complainant.username} complained about {self.complained_user.username} for bike {self.bike.name}"


class RemovalRequest(models.Model):
    bike = models.ForeignKey(Bike, on_delete=models.CASCADE)
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE)  # owner
    reason = models.TextField()
    removal_date = models.DateField(null=True, blank=True)  # predefined date to remove bike from rent
    status = models.CharField(max_length=20, default='pending')  # pending, approved, denied
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user.username} requested removal of {self.bike.name} - {self.status}"


class Notification(models.Model):
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name='notifications')
    message = models.TextField()
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Notification for {self.user.username}: {self.message[:50]}..."
