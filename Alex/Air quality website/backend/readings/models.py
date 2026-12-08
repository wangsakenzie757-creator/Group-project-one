from django.db import models

class Reading(models.Model):
    reading_id = models.AutoField(primary_key=True)
    device_id = models.IntegerField()
    pm_1 = models.IntegerField(null=True, blank=True)
    pm_2_5 = models.IntegerField(null=True, blank=True)
    pm_10 = models.IntegerField(null=True, blank=True)
    temperature = models.IntegerField(null=True, blank=True)
    humidity = models.IntegerField(null=True, blank=True)
    pressure = models.IntegerField(null=True, blank=True)
    measured_at = models.DateTimeField()

    class Meta:
        db_table = 'reading'
        managed = False


class Prediction(models.Model):
    prediction_id = models.AutoField(primary_key=True)
    device_id = models.IntegerField()
    made_at = models.DateTimeField(auto_now_add=True)
    target_time = models.DateTimeField()
    hours_ahead = models.PositiveSmallIntegerField()
    pm_2_5 = models.FloatField()

    class Meta:
        db_table = 'prediction'
        managed = False