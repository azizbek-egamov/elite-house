from django.shortcuts import render
from rest_framework.views import APIView
from rest_framework import generics
from rest_framework.response import Response
from rest_framework import status
from .serializers import *
from main.models import *
from django.utils import timezone
from datetime import timedelta
from rest_framework.permissions import IsAuthenticated
from django.shortcuts import get_object_or_404
from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi

# Create your views here.

class LeadStageApi(generics.ListAPIView):
    queryset = LeadStage.objects.all()
    serializer_class = LeadStageSerializer

class OperatorListApi(generics.ListAPIView):
    queryset = CallOperator.objects.all()
    serializer_class = OperatorSerializer

class OperatorCreateApi(generics.CreateAPIView):
    queryset = CallOperator.objects.all()
    serializer_class = OperatorSerializer

class OperatorApi(generics.RetrieveUpdateDestroyAPIView):
    queryset = CallOperator.objects.all()
    serializer_class = OperatorSerializer
    lookup_field = 'id'

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi
from django.shortcuts import get_object_or_404
from .serializers import LeadSerializer
from main.models import Lead

class LeadApi(APIView):
    @swagger_auto_schema(
        manual_parameters=[
            openapi.Parameter(
                'operator',
                openapi.IN_QUERY,
                description="Operator ID",
                type=openapi.TYPE_INTEGER
            )
        ]
    )
    def get(self, request, pk=None):
        operator_id = request.GET.get('operator')
        
        if pk:
            item = get_object_or_404(Lead, pk=pk)
            serializer = LeadSerializer(item)
        else:
            queryset = Lead.objects.all()
            if operator_id:
                queryset = queryset.filter(operator=operator_id)
            serializer = LeadSerializer(queryset, many=True)
        
        return Response(serializer.data)

    @swagger_auto_schema(request_body=LeadSerializer)
    def post(self, request):
        serializer = LeadSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    
class LealDetailApi(APIView):

    def get_object(self, pk):
        return get_object_or_404(Lead, pk=pk)

    def get(self, request, pk):
        product = self.get_object(pk)
        serializer = LeadSerializer(product)
        return Response(serializer.data)

    def put(self, request, pk):
        item = get_object_or_404(Lead, pk=pk)
        serializer = LeadSerializer(item, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    def patch(self, request, pk):
        item = get_object_or_404(Lead, pk=pk)
        serializer = LeadSerializer(item, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, pk):
        item = get_object_or_404(Lead, pk=pk)
        item.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)