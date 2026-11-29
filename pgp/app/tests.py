from django.test import TestCase
from app.forms import DynamicVoteForm
from unittest.mock import MagicMock

class DynamicVoteFormTest(TestCase):
    def test_dynamic_vote_form_valid_scores(self):
        song1 = MagicMock(id=1, title="Song 1", artist="Artist 1")
        song2 = MagicMock(id=2, title="Song 2", artist="Artist 2")
        songs = [song1, song2]

        data = {
            'track-1': '12',
            'track-2': '10',
        }
        form = DynamicVoteForm(data=data, songs=songs)
        self.assertTrue(form.is_valid())
        self.assertEqual(form.cleaned_data['track-1'], '12')
        self.assertEqual(form.cleaned_data['track-2'], '10')

    def test_dynamic_vote_form_duplicate_scores_invalid(self):
        song1 = MagicMock(id=1, title="Song 1", artist="Artist 1")
        song2 = MagicMock(id=2, title="Song 2", artist="Artist 2")
        songs = [song1, song2]

        # Duplicate score 12 used for both songs
        data = {
            'track-1': '12',
            'track-2': '12',
        }
        form = DynamicVoteForm(data=data, songs=songs)
        self.assertFalse(form.is_valid())


from django.contrib.auth.models import User
from django.utils import timezone
from app.models import Round, Player, Song, Vote

class VoteViewTest(TestCase):
    def setUp(self):
        self.user1 = User.objects.create_user(username='user1', password='password')
        self.user2 = User.objects.create_user(username='user2', password='password')
        
        self.player1 = Player.objects.get(user=self.user1)
        self.player2 = Player.objects.get(user=self.user2)

        self.round = Round.objects.create(
            name='Test Round',
            description='Desc',
            start_date=timezone.now() - timezone.timedelta(days=2),
            end_date=timezone.now() + timezone.timedelta(days=2),
            organizer=self.user1
        )

        self.song1 = Song.objects.create(round=self.round, player=self.player1, title='My Song', artist='My Artist', spotify_url='https://open.spotify.com/track/1')
        self.song2 = Song.objects.create(round=self.round, player=self.player2, title='Other Song', artist='Other Artist', spotify_url='https://open.spotify.com/track/2')

    def test_vote_view_excludes_own_song(self):
        self.client.login(username='user1', password='password')
        response = self.client.get(f'/round/{self.round.pk}/vote/')
        self.assertEqual(response.status_code, 200)
        
        songs_in_context = list(response.context['songs'])
        self.assertNotIn(self.song1, songs_in_context)
        self.assertIn(self.song2, songs_in_context)


from app.utils import get_form_chart_data

class FormChartDataTest(TestCase):
    def setUp(self):
        self.u1 = User.objects.create_user(username='player_a', password='pw')
        self.u2 = User.objects.create_user(username='player_b', password='pw')
        self.p1 = Player.objects.get(user=self.u1)
        self.p2 = Player.objects.get(user=self.u2)

        self.r1 = Round.objects.create(
            name='Round 1', description='R1', start_date=timezone.now() - timezone.timedelta(days=10),
            end_date=timezone.now() - timezone.timedelta(days=9), organizer=self.u1, round_finished=True
        )
        self.r2 = Round.objects.create(
            name='Round 2', description='R2', start_date=timezone.now() - timezone.timedelta(days=5),
            end_date=timezone.now() - timezone.timedelta(days=4), organizer=self.u1, round_finished=True
        )

        # Player A: total score 50 (R1=20, R2=30)
        Song.objects.create(round=self.r1, player=self.p1, title='S1', artist='A1', spotify_url='http://sp1', total_score=20)
        Song.objects.create(round=self.r2, player=self.p1, title='S2', artist='A1', spotify_url='http://sp2', total_score=30)

        # Player B: total score 40 (R1=40)
        Song.objects.create(round=self.r1, player=self.p2, title='S3', artist='A2', spotify_url='http://sp3', total_score=40)

    def test_get_form_chart_data(self):
        data = get_form_chart_data(limit=10)
        self.assertIsNotNone(data)
        self.assertEqual(data['num_rounds'], 2)
        leaderboard = data['leaderboard']
        self.assertEqual(len(leaderboard), 2)
        # Player A should be #1 (50p) and Player B #2 (40p)
        self.assertEqual(leaderboard[0]['nickname'], 'player_a')
        self.assertEqual(leaderboard[0]['total_points'], 50)
        self.assertEqual(leaderboard[1]['nickname'], 'player_b')
        self.assertEqual(leaderboard[1]['total_points'], 40)


from django.core.cache import cache
from django.urls import reverse
from unittest.mock import patch


class CombinedSongSearchTest(TestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user(username='search_user', password='pw')
        self.client.login(username='search_user', password='pw')
        self.mock_songs = [
            MagicMock(dato='2024-01-01', artist='Sting', tittel='Englishman in New York', levert_av='Ola', tema='80-tall', spotify='http://sp/1'),
            MagicMock(dato='2024-01-02', artist='Other Artist', tittel='Harvest Song', levert_av='Kari', tema='Innhøsting', spotify='http://sp/2'),
            MagicMock(dato='2024-01-03', artist='Diana Ross', tittel='Upside Down', levert_av='Per', tema='Disco', spotify='http://sp/3'),
            MagicMock(dato='2024-01-04', artist='Diana Ross And the Supremes', tittel='Stop!', levert_av='Pål', tema='Motown', spotify='http://sp/4'),
            MagicMock(dato='2024-01-05', artist='Madiana Rosenhoff', tittel='Noe Anna', levert_av='Espen', tema='Pop', spotify='http://sp/5'),
        ]

    def tearDown(self):
        cache.clear()

    def _search(self, query):
        with patch('app.views.get_combined_song_data', return_value=self.mock_songs):
            response = self.client.get(reverse('combined_song_data_view'), {'search[value]': query})
        self.assertEqual(response.status_code, 200)
        return [item['artist'] for item in response.json()['data']]

    def test_search_sting_excludes_innhosting(self):
        artists = self._search('Sting')
        self.assertEqual(artists, ['Sting'])

    def test_search_diana_ro_matches_word_start_only(self):
        artists = self._search('diana ro')
        self.assertEqual(set(artists), {'Diana Ross', 'Diana Ross And the Supremes'})
        self.assertNotIn('Madiana Rosenhoff', artists)


class HomeHeroStatusTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='hero_user', password='pw')
        self.player = Player.objects.get(user=self.user)
        self.client.login(username='hero_user', password='pw')

    def test_home_hero_status_no_active_round(self):
        response = self.client.get(reverse('home'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Ingen aktiv runde no.')

    def test_home_hero_status_active_round_needs_song(self):
        Round.objects.create(
            name='Haustrunde',
            description='Test',
            start_date=timezone.now() + timezone.timedelta(days=2),
            end_date=timezone.now() + timezone.timedelta(days=5),
            organizer=self.user,
        )
        response = self.client.get(reverse('home'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Hugs frist for å levere låt til Haustrunde:')


class RoundWinnersParticipationTest(TestCase):
    def setUp(self):
        self.u1 = User.objects.create_user(username='w1', password='pw')
        self.u2 = User.objects.create_user(username='w2', password='pw')
        self.p1 = Player.objects.get(user=self.u1)
        self.p2 = Player.objects.get(user=self.u2)
        self.r = Round.objects.create(
            name='Vinnarrunde', description='Test',
            start_date=timezone.now() - timezone.timedelta(days=5),
            end_date=timezone.now() - timezone.timedelta(days=1),
            organizer=self.u1, round_finished=True,
        )
        s1 = Song.objects.create(round=self.r, player=self.p1, title='T1', artist='A1', spotify_url='http://sp/1', total_score=12)
        Song.objects.create(round=self.r, player=self.p2, title='T2', artist='A2', spotify_url='http://sp/2', total_score=0)
        Vote.objects.create(player=self.p1, song=Song.objects.get(player=self.p2), score=12)
        Vote.objects.create(player=self.p2, song=s1, score=12)
        self.client.login(username='w1', password='pw')

    def test_winners_page_shows_participation_percentage(self):
        response = self.client.get(reverse('round_winners'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, '100 %')
