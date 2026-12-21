from django.db import transaction
from django.db.models import Count, Q
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from .models import Event, Reservation
from .serializers import EventSerializer, ReservationSerializer


class EventViewSet(viewsets.ModelViewSet):
    serializer_class = EventSerializer

    def get_queryset(self):
        queryset = Event.objects.annotate(
            confirmed_reservations_count=Count(
                'reservations', filter=Q(reservations__status=Reservation.Status.CONFIRMED), distinct=True
            )
        )
        status_param = self.request.query_params.get('status')
        venue_param = self.request.query_params.get('venue')
        if status_param:
            queryset = queryset.filter(status=status_param)
        if venue_param:
            queryset = queryset.filter(venue__icontains=venue_param)
        return queryset


class ReservationViewSet(viewsets.ModelViewSet):
    serializer_class = ReservationSerializer
    http_method_names = ['get', 'post', 'head', 'options']

    def get_queryset(self):
        queryset = Reservation.objects.select_related('event').all()
        event_id = self.request.query_params.get('event_id')
        if event_id:
            queryset = queryset.filter(event_id=event_id)
        return queryset

    @action(detail=True, methods=['post'])
    def cancel(self, request, pk=None):
        with transaction.atomic():
            # Lock reservation first, then its event, so concurrent cancel requests are serialized.
            reservation = Reservation.objects.select_for_update().select_related('event').get(pk=pk)
            event = Event.objects.select_for_update().get(pk=reservation.event_id)
            if reservation.status == Reservation.Status.CANCELLED:
                return Response({'error': 'Already cancelled.'}, status=status.HTTP_400_BAD_REQUEST)
            event.available_seats += reservation.seats_reserved
            if event.available_seats > event.total_seats:
                # Defensive guard against inconsistent legacy data.
                return Response({'error': 'Cancellation would exceed event capacity.'}, status=status.HTTP_409_CONFLICT)
            event.save(update_fields=['available_seats'])
            reservation.status = Reservation.Status.CANCELLED
            reservation.save(update_fields=['status'])
        return Response(self.get_serializer(reservation).data, status=status.HTTP_200_OK)
