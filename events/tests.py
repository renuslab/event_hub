from datetime import date, timedelta

from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from .models import Event, Reservation


class EventAPITests(APITestCase):

    def setUp(self):
        self.event = Event.objects.create(
            title="Django Conference",
            venue="Technopark, Trivandrum",
            date=date.today() + timedelta(days=30),
            total_seats=100,
            available_seats=100,
            status=Event.Status.UPCOMING,
        )

        self.event_url = reverse("event-list")

    def test_create_event(self):

        payload = {
            "title": "Python Conference",
            "venue": "Kochi",
            "date": str(date.today() + timedelta(days=60)),
            "total_seats": 200,
            "available_seats": 200,
            "status": "upcoming",
        }

        response = self.client.post(self.event_url, payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        self.assertEqual(response.data["title"], "Python Conference")

    def test_list_events(self):

        response = self.client.get(self.event_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_filter_events_by_status(self):

        response = self.client.get(self.event_url, {"status": "upcoming"})

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.assertEqual(len(response.data), 1)

    def test_filter_events_by_venue(self):

        response = self.client.get(self.event_url, {"venue": "trivandrum"})

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.assertEqual(len(response.data), 1)

    def test_available_seats_cannot_exceed_total(self):

        payload = {
            "title": "Invalid Event",
            "venue": "Kochi",
            "date": str(date.today() + timedelta(days=60)),
            "total_seats": 100,
            "available_seats": 150,
            "status": "upcoming",
        }

        response = self.client.post(self.event_url, payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)


class ReservationAPITests(APITestCase):

    def setUp(self):

        self.event = Event.objects.create(
            title="Django Conference",
            venue="Technopark, Trivandrum",
            date=date.today() + timedelta(days=30),
            total_seats=5,
            available_seats=5,
            status=Event.Status.UPCOMING,
        )

        self.reservation_url = reverse("reservation-list")

    def create_reservation(self, seats=2):

        payload = {
            "event": self.event.id,
            "attendee_name": "Priya Sharma",
            "attendee_email": "priya@example.com",
            "seats_reserved": seats,
        }

        return self.client.post(self.reservation_url, payload, format="json")

    def test_create_reservation(self):

        response = self.create_reservation(seats=2)

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        self.event.refresh_from_db()

        self.assertEqual(self.event.available_seats, 3)

    def test_overbooking_is_rejected(self):

        response = self.create_reservation(seats=6)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

        self.event.refresh_from_db()

        self.assertEqual(self.event.available_seats, 5)

    def test_cancel_reservation_restores_seats(self):

        create_response = self.create_reservation(seats=2)

        reservation_id = create_response.data["id"]

        cancel_url = reverse("reservation-cancel", args=[reservation_id])

        response = self.client.post(cancel_url, {}, format="json")

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.event.refresh_from_db()

        self.assertEqual(self.event.available_seats, 5)

        self.assertEqual(response.data["status"], Reservation.Status.CANCELLED)

    def test_already_cancelled_reservation(self):

        create_response = self.create_reservation(seats=2)

        reservation_id = create_response.data["id"]

        cancel_url = reverse("reservation-cancel", args=[reservation_id])

        first_response = self.client.post(cancel_url, {}, format="json")

        second_response = self.client.post(cancel_url, {}, format="json")

        self.assertEqual(first_response.status_code, status.HTTP_200_OK)

        self.assertEqual(second_response.status_code, status.HTTP_400_BAD_REQUEST)

        self.event.refresh_from_db()

        self.assertEqual(self.event.available_seats, 5)

    def test_completed_event_rejects_reservation(self):

        self.event.status = Event.Status.COMPLETED
        self.event.save(update_fields=["status"])

        response = self.create_reservation(seats=1)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_reservation_delete_is_not_allowed(self):

        create_response = self.create_reservation(seats=1)

        reservation_id = create_response.data["id"]

        detail_url = reverse("reservation-detail", args=[reservation_id])

        response = self.client.delete(detail_url)

        self.assertEqual(response.status_code, status.HTTP_405_METHOD_NOT_ALLOWED)
