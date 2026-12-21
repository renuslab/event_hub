from datetime import date
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase
from .models import Event, Reservation


class EventHubAPITests(APITestCase):
    def setUp(self):
        self.event = Event.objects.create(
            title='DjangoCon', venue='Mumbai Convention Centre', date=date(2027, 2, 10),
            total_seats=5, available_seats=5,
        )

    def test_create_reservation_deducts_seats(self):
        response = self.client.post('/api/reservations/', {
            'event': self.event.id, 'attendee_name': 'Priya Sharma',
            'attendee_email': 'priya@example.com', 'seats_reserved': 2,
        }, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.event.refresh_from_db()
        self.assertEqual(self.event.available_seats, 3)

    def test_overbooking_is_rejected(self):
        self.event.available_seats = 1
        self.event.save(update_fields=['available_seats'])
        response = self.client.post('/api/reservations/', {
            'event': self.event.id, 'attendee_name': 'Priya Sharma',
            'attendee_email': 'priya@example.com', 'seats_reserved': 2,
        }, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Reservation.objects.count(), 0)

    def test_cancel_restores_seats_once(self):
        reservation = Reservation.objects.create(
            event=self.event, attendee_name='Priya Sharma',
            attendee_email='priya@example.com', seats_reserved=2,
        )
        self.event.available_seats = 3
        self.event.save(update_fields=['available_seats'])
        response = self.client.post(f'/api/reservations/{reservation.id}/cancel/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.event.refresh_from_db()
        self.assertEqual(self.event.available_seats, 5)
        second_response = self.client.post(f'/api/reservations/{reservation.id}/cancel/')
        self.assertEqual(second_response.status_code, status.HTTP_400_BAD_REQUEST)
        self.event.refresh_from_db()
        self.assertEqual(self.event.available_seats, 5)

    def test_event_filters(self):
        response = self.client.get('/api/events/?status=upcoming&venue=mumbai')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)

    def test_reservation_filter_by_event(self):
        Reservation.objects.create(
            event=self.event, attendee_name='A', attendee_email='a@example.com', seats_reserved=1,
        )
        response = self.client.get(f'/api/reservations/?event_id={self.event.id}')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
