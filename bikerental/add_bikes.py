import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'bikerental.settings')
django.setup()

from home.models import Bike

# Sample bikes data
bikes_data = [
    {
        'name': 'Mountain Explorer',
        'bike_type': 'Mountain',
        'location': 'Himalayan Base',
        'price_per_hour': 50.00,
        'description': 'Perfect for rugged terrains and mountain trails.',
    },
    {
        'name': 'Urban Cruiser',
        'bike_type': 'Cruiser',
        'location': 'City Center',
        'price_per_hour': 30.00,
        'description': 'Comfortable bike for city rides and leisure.',
    },
    {
        'name': 'Road Racer',
        'bike_type': 'Road',
        'location': 'Highway Outpost',
        'price_per_hour': 60.00,
        'description': 'High-speed bike for road enthusiasts.',
    },
    {
        'name': 'Electric Glide',
        'bike_type': 'Electric',
        'location': 'Tech Park',
        'price_per_hour': 80.00,
        'description': 'Eco-friendly electric bike with assisted pedaling.',
    },
    {
        'name': 'Hybrid Adventurer',
        'bike_type': 'Hybrid',
        'location': 'Forest Edge',
        'price_per_hour': 45.00,
        'description': 'Versatile bike for both road and trail.',
    },
    {
        'name': 'Touring Pro',
        'bike_type': 'Touring',
        'location': 'Tourist Hub',
        'price_per_hour': 55.00,
        'description': 'Ideal for long-distance touring and vacations.',
    },
    {
        'name': 'BMX Freestyle',
        'bike_type': 'BMX',
        'location': 'Park Area',
        'price_per_hour': 40.00,
        'description': 'Fun bike for tricks and freestyle riding.',
    },
    {
        'name': 'Folding Compact',
        'bike_type': 'Folding',
        'location': 'Metro Station',
        'price_per_hour': 35.00,
        'description': 'Portable bike for commuters and storage.',
    },
    {
        'name': 'Vintage Classic',
        'bike_type': 'Vintage',
        'location': 'Heritage Site',
        'price_per_hour': 70.00,
        'description': 'Retro-styled bike for a classic experience.',
    },
    {
        'name': 'Kids Bike',
        'bike_type': 'Kids',
        'location': 'kottayam',
        'price_per_hour': 20.00,
        'description': 'Safe and fun bike for children.',
    },
]

for bike_data in bikes_data:
    bike, created = Bike.objects.get_or_create(
        name=bike_data['name'],
        defaults=bike_data
    )
    if created:
        print(f"Created bike: {bike.name}")
    else:
        print(f"Bike already exists: {bike.name}")

print("Sample bikes added successfully!")
