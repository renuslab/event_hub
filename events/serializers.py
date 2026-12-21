from django.db import transaction
from rest_framework import serializers
from .models import Event, Reservation


class EventSerializer(serializers.ModelSerializer):
    reservations_count = serializers.SerializerMethodField()

    class Meta:
        model = Event
        fields = [
            'id', 'title', 'venue', 'date', 'total_seats',
            'available_seats', 'status', 'created_at', 'reservations_count',
        ]
        read_only_fields = ['id', 'created_at', 'reservations_count']

    def get_reservations_count(self, obj):
        # Count confirmed reservations only; the viewset prefetches/annotates where appropriate.
        return getattr(obj, 'confirmed_reservations_count', None) if hasattr(obj, 'confirmed_reservations_count') else obj.reservations.filter(status=Reservation.Status.CONFIRMED).count()

    def validate(self, attrs):
        total = attrs.get('total_seats', getattr(self.instance, 'total_seats', None))
        available = attrs.get('available_seats', getattr(self.instance, 'available_seats', None))
        if total is not None and available is not None and available > total:
            raise serializers.ValidationError({'available_seats': 'available_seats cannot exceed total_seats.'})
        if self.instance is not None and total is not None and available is not None:
            confirmed_seats = sum(self.instance.reservations.filter(status=Reservation.Status.CONFIRMED).values_list('seats_reserved', flat=True))
            if total - available < confirmed_seats:
                raise serializers.ValidationError({'available_seats': 'Seat capacity cannot be reduced below the number of confirmed reserved seats.'})
        return attrs


class ReservationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Reservation
        fields = ['id', 'event', 'attendee_name', 'attendee_email', 'seats_reserved', 'status', 'created_at']
        read_only_fields = ['id', 'status', 'created_at']

    def validate_seats_reserved(self, value):
        if value < 1:
            raise serializers.ValidationError('Must reserve at least 1 seat.')
        return value

    def validate(self, attrs):
        event = attrs.get('event', getattr(self.instance, 'event', None))
        seats = attrs.get('seats_reserved', getattr(self.instance, 'seats_reserved', 0))
        if event and event.status not in (Event.Status.UPCOMING, Event.Status.ONGOING):
            raise serializers.ValidationError({'event': f'Cannot reserve seats for a {event.status} event.'})
        if event and seats > event.available_seats:
            raise serializers.ValidationError({'seats_reserved': f'Only {event.available_seats} seat(s) available.'})
        return attrs

    def create(self, validated_data):
        # Recheck availability while holding the event row lock. This is the authoritative check.
        event_id = validated_data['event'].pk
        seats = validated_data['seats_reserved']
        with transaction.atomic():
            event = Event.objects.select_for_update().get(pk=event_id)
            if event.status not in (Event.Status.UPCOMING, Event.Status.ONGOING):
                raise serializers.ValidationError({'event': f'Cannot reserve seats for a {event.status} event.'})
            if seats > event.available_seats:
                raise serializers.ValidationError({'seats_reserved': f'Only {event.available_seats} seat(s) available.'})
            event.available_seats -= seats
            event.save(update_fields=['available_seats'])
            return Reservation.objects.create(**{**validated_data, 'event': event})

    def update(self, instance, validated_data):
        raise serializers.ValidationError('Reservations cannot be edited. Cancel this reservation and create a new one.')
