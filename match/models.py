from django.db import models
from django.contrib.auth.models import User

class UserInteraction(models.Model):
    INTERACTION_CHOICES = [
        ('LIKE', 'Like'),
        ('DISLIKE', 'Dislike'),
        ('NEUTRAL', 'Neutral'),
    ]
    
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='interactions')
    # Stored as CharField since 'identifier' in the JSON is a string (e.g., "1012539")
    restaurant_identifier = models.CharField(max_length=50, db_index=True)
    interaction = models.CharField(max_length=7, choices=INTERACTION_CHOICES)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('user', 'restaurant_identifier')  # Prevents duplicate votes
        verbose_name = "User Interaction"
        verbose_name_plural = "User Interactions"

    def __str__(self):
        return f"{self.user.username} - {self.restaurant_identifier} - {self.interaction}"
