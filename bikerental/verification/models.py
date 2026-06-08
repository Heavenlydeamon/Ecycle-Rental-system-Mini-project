from django.db import models

class FakeAadhaar(models.Model):
    number = models.CharField(max_length=12, unique=True)

    def __str__(self):
        return self.number
