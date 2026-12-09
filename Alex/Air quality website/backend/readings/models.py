from django.db import models

class Reading(models.Model):
    reading_id = models.AutoField(primary_key=True)
    device_id = models.IntegerField()
    pm_1 = models.FloatField(null=True, blank=True)
    pm_2_5 = models.FloatField(null=True, blank=True)
    pm_10 = models.FloatField(null=True, blank=True)
    temperature = models.FloatField(null=True, blank=True)
    humidity = models.FloatField(null=True, blank=True)
    pressure = models.FloatField(null=True, blank=True)
    measured_at = models.DateTimeField()

    class Meta:
        db_table = 'reading'
        managed = False


class Prediction(models.Model):
    prediction_id = models.AutoField(primary_key=True)
    device_id = models.IntegerField()
    predicted_for = models.DateTimeField()
    pm_2_5 = models.FloatField()
    pm_10 = models.FloatField()
    model_version = models.CharField(max_length=50)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'prediction'
        managed = False