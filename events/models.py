from django.db import models
from django.db.models import Q, F


class Event(models.Model):
    class Status(models.TextChoices):
        UPCOMING = 'upcoming', 'Upcoming'
        ONGOING = 'ongoing', 'Ongoing'
        COMPLETED = 'completed', 'Completed'
        CANCELLED = 'cancelled', 'Cancelled'

    title = models.CharField(max_length=200)
    venue = models.CharField(max_length=200)
    date = models.DateField()
    total_seats = models.PositiveIntegerField()
    available_seats = models.PositiveIntegerField()
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.UPCOMING)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['date', 'id']
        # constraints = [
        #     models.CheckConstraint(condition=Q(available_seats__lte=F('total_seats')), name='event_available_lte_total'),
        # ]

        constraints = [
            models.CheckConstraint(
                condition=Q(total_seats__gte=1), name="event_total_seats_gte_one"
            ),
            models.CheckConstraint(
                condition=Q(available_seats__lte=F("total_seats")),
                name="event_available_lte_total",
            ),
        ]

        indexes = [
            models.Index(fields=['status', 'date'], name='event_status_date_idx'),
            models.Index(fields=['venue'], name='event_venue_idx'),
        ]

    def __str__(self):
        return f'{self.title} at {self.venue}'


class Reservation(models.Model):
    class Status(models.TextChoices):
        CONFIRMED = 'confirmed', 'Confirmed'
        CANCELLED = 'cancelled', 'Cancelled'

    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name='reservations')
    attendee_name = models.CharField(max_length=200)
    attendee_email = models.EmailField()
    seats_reserved = models.PositiveIntegerField()
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.CONFIRMED)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at', '-id']
        constraints = [
            models.CheckConstraint(condition=Q(seats_reserved__gte=1), name='reservation_seats_gte_one'),
        ]
        indexes = [models.Index(fields=['event', 'status'], name='reservation_event_status_idx')]

    def __str__(self):
        return f'{self.attendee_name} - {self.event.title} ({self.seats_reserved} seats)'
