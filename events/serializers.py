
from django.db import transaction
from django.db.models import Sum
from rest_framework import serializers

from .models import Event, Reservation


class EventSerializer(serializers.ModelSerializer):

    reservations_count = serializers.SerializerMethodField()

    class Meta:
        model = Event

        fields = [
            'id',
            'title',
            'venue',
            'date',
            'total_seats',
            'available_seats',
            'status',
            'created_at',
            'reservations_count',
        ]

        read_only_fields = [
            'id',
            'created_at',
            'reservations_count',
        ]

    def get_reservations_count(self, obj):
        # Use the annotated count when provided by the ViewSet.
        annotated_count = getattr(
            obj, 'confirmed_reservations_count', None
        )

        if annotated_count is not None:
            return annotated_count

        # Otherwise, calculate the count directly.
        return obj.reservations.filter(
            status=Reservation.Status.CONFIRMED
        ).count()

    def validate(self, attrs):

        total_seats = attrs.get(
            'total_seats',
            self.instance.total_seats if self.instance else None
        )

        available_seats = attrs.get(
            'available_seats',
            self.instance.available_seats if self.instance else None
        )

        # An event must have at least one seat.
        if total_seats is not None and total_seats < 1:
            raise serializers.ValidationError({
                'total_seats': 'An event must have at least one seat.'
            })

        # Available seats cannot exceed total seats.
        if (
            total_seats is not None
            and available_seats is not None
            and available_seats > total_seats
        ):
            raise serializers.ValidationError({
                'available_seats':
                    'available_seats cannot exceed total_seats.'
            })

        # Protect existing confirmed reservations when updating capacity.
        if (
            self.instance
            and (
                'total_seats' in attrs
                or 'available_seats' in attrs
            )
        ):
            confirmed_seats = (
                self.instance.reservations.filter(
                    status=Reservation.Status.CONFIRMED
                ).aggregate(
                    total=Sum('seats_reserved')
                )['total'] or 0
            )

            if total_seats - available_seats < confirmed_seats:
                raise serializers.ValidationError({
                    'available_seats':
                        'Seat capacity cannot be reduced below '
                        'the number of confirmed reserved seats.'
                })

        return attrs


class ReservationSerializer(serializers.ModelSerializer):

    class Meta:
        model = Reservation

        fields = [
            'id',
            'event',
            'attendee_name',
            'attendee_email',
            'seats_reserved',
            'status',
            'created_at',
        ]

        read_only_fields = [
            'id',
            'status',
            'created_at',
        ]

    def validate_seats_reserved(self, value):

        if value < 1:
            raise serializers.ValidationError(
                'Must reserve at least 1 seat.'
            )

        return value

    def validate(self, attrs):

        event = attrs.get('event')
        seats = attrs.get('seats_reserved', 0)

        if event.status not in (
            Event.Status.UPCOMING,
            Event.Status.ONGOING
        ):
            raise serializers.ValidationError({
                'event':
                    f'Cannot reserve seats for a {event.status} event.'
            })

        if seats > event.available_seats:
            raise serializers.ValidationError({
                'seats_reserved':
                    f'Only {event.available_seats} seat(s) available.'
            })

        return attrs

    def create(self, validated_data):

        event_id = validated_data['event'].pk
        seats = validated_data['seats_reserved']

        # Start a database transaction.
        with transaction.atomic():

            # Lock the event row until the transaction completes.
            event = Event.objects.select_for_update().get(
                pk=event_id
            )

            # Recheck event status after acquiring the lock.
            if event.status not in (
                Event.Status.UPCOMING,
                Event.Status.ONGOING
            ):
                raise serializers.ValidationError({
                    'event':
                        f'Cannot reserve seats for a {event.status} event.'
                })

            # Recheck availability using the latest database value.
            if seats > event.available_seats:
                raise serializers.ValidationError({
                    'seats_reserved':
                        f'Only {event.available_seats} seat(s) available.'
                })

            # Deduct available seats.
            event.available_seats -= seats

            event.save(update_fields=['available_seats'])

            # Create reservation in the same transaction.
            validated_data['event'] = event

            reservation = Reservation.objects.create(
                **validated_data
            )

            return reservation

    def update(self, instance, validated_data):

        raise serializers.ValidationError(
            'Reservations cannot be edited. '
            'Cancel this reservation and create a new one.'
        )
