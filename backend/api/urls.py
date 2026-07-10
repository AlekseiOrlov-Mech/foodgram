from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (AvatarUserViewSet, IngredientViewSet, RecipeViewSet,
                    TagViewSet, UserViewSet)


router = DefaultRouter()
router.register('users/me', AvatarUserViewSet, basename='user_avatar')
router.register('users', UserViewSet, basename='users')
router.register('tags', TagViewSet)
router.register('ingredients', IngredientViewSet)
router.register('recipes', RecipeViewSet)

urlpatterns = [
    path('', include(router.urls)),
    path('auth/', include('djoser.urls.authtoken')),
]
