from django.contrib import admin
from django.db.models import Count

from .models import (CustomUser, FavoriteRecipes, Ingredient, Recipe,
                     RecipeIngredient, Subscription, Tag)


@admin.register(CustomUser)
class CustomUserAdmin(admin.ModelAdmin):
    list_display = ('id', 'email', 'username')
    search_fields = ('email', 'username')
    list_filter = ('is_superuser', 'is_staff')


admin.site.register(Tag)


@admin.register(Ingredient)
class IngredientAdmin(admin.ModelAdmin):
    list_display = ('name', 'measurement_unit')
    search_fields = ('name',)


@admin.register(Recipe)
class RecipeAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'author', 'favorite_recipes_count')
    search_fields = ('author', 'name')
    list_filter = ('tags',)

    def get_queryset(self, request):
        queryset = super().get_queryset(request)
        return queryset.annotate(_favorite_count=Count('favorite_recipes'))

    def favorite_recipes_count(self, obj):
        return obj.favorite_recipes.count()
    favorite_recipes_count.short_description = 'В избранном'


admin.site.register(RecipeIngredient)
admin.site.register(Subscription)
admin.site.register(FavoriteRecipes)
