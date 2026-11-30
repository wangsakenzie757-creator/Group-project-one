from django.db import models

class Reading(models.Model):
    topic = models.CharField(max_length=100, db_index=True)
    value = models.FloatField()
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

# Create your models here.
