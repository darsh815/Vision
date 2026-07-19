from django.core.management.base import BaseCommand
from home.models import City

class Command(BaseCommand):
    help = 'Fix typos in database - specifically Ahemdabad to Ahmedabad'

    def handle(self, *args, **options):
        # Fix Ahemdabad typo
        cities_fixed = City.objects.filter(City_Name='Ahemdabad').update(City_Name='Ahmedabad')
        if cities_fixed:
            self.stdout.write(self.style.SUCCESS(f'Fixed {cities_fixed} city name(s): Ahemdabad → Ahmedabad'))
        else:
            self.stdout.write(self.style.WARNING('No cities with typo "Ahemdabad" found'))
        
        # List all cities
        all_cities = City.objects.all()
        self.stdout.write(self.style.SUCCESS(f'\nAll cities in database:'))
        for city in all_cities:
            self.stdout.write(f'  - {city.City_Name}')
