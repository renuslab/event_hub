
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from threading import Barrier
from unittest import skipUnless

from django.db import close_old_connections, connection, connections
from django.test import TransactionTestCase
from django.urls import reverse

from rest_framework import status
from rest_framework.test import APIClient

from .models import Event, Reservation


@skipUnless(
    connection.vendor == "postgresql",
    "This concurrency test requires PostgreSQL."
)
class ConcurrentReservationTests(TransactionTestCase):

    def setUp(self):

        # Create an event with only ONE available seat.
        self.event = Event.objects.create(
            title="Concurrency Test Event",
            venue="Technopark, Trivandrum",
            date=date.today() + timedelta(days=30),
            total_seats=1,
            available_seats=1,
            status=Event.Status.UPCOMING
        )

        self.url = reverse("reservation-list")

    def submit_reservation(self, barrier, attendee_name):

        # Each worker gets its own database connection.
        close_old_connections()

        try:
            client = APIClient()

            # Make both requests start together.
            barrier.wait(timeout=10)

            payload = {
                "event": self.event.pk,
                "attendee_name": attendee_name,
                "attendee_email": f"{attendee_name.lower()}@example.com",
                "seats_reserved": 1
            }

            response = client.post(
                self.url,
                payload,
                format="json"
            )

            return response.status_code

        finally:
            connections.close_all()

    def test_two_users_cannot_book_last_seat(self):

        # Synchronize two independent booking requests.
        barrier = Barrier(2)

        with ThreadPoolExecutor(max_workers=2) as executor:

            futures = [
                executor.submit(
                    self.submit_reservation,
                    barrier,
                    "Priya"
                ),
                executor.submit(
                    self.submit_reservation,
                    barrier,
                    "Rahul"
                )
            ]

            results = [
                future.result(timeout=30)
                for future in futures
            ]

        # Exactly one request must succeed.
        self.assertCountEqual(
            results,
            [
                status.HTTP_201_CREATED,
                status.HTTP_400_BAD_REQUEST
            ]
        )

        # Verify final database state.
        self.event.refresh_from_db()

        self.assertEqual(
            self.event.available_seats,
            0
        )

        confirmed_reservations = Reservation.objects.filter(
            event=self.event,
            status=Reservation.Status.CONFIRMED
        ).count()

        self.assertEqual(
            confirmed_reservations,
            1
        )
