from rest_framework import serializers
from main import models

class LeadSerializer(serializers.ModelSerializer):
    class Meta:
        model = models.Lead
        fields = "__all__"
        
class OperatorSerializer(serializers.ModelSerializer):
    class Meta:
        model = models.CallOperator
        fields = "__all__"
        
class LeadStageSerializer(serializers.ModelSerializer):
    class Meta:
        model = models.LeadStage
        fields = ['id', 'name', 'key', 'is_system_stage']