# signals.py
from django.core.cache import cache
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver
from django.contrib.auth.models import User
from .models import LegacySong, Player, Round, Song

@receiver(post_save, sender=User)
def create_player_for_new_user(sender, instance, created, **kwargs):
    if created:
        Player.objects.get_or_create(user=instance, nickname=instance.username)


@receiver([post_save, post_delete], sender=Round)
@receiver([post_save, post_delete], sender=Song)
@receiver([post_save, post_delete], sender=LegacySong)
def invalidate_combined_songs_cache(sender, **kwargs):
    cache.delete('combined_songs_data_dicts')
