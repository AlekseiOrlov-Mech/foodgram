from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (IngredientViewSet, RecipeViewSet, TagViewSet, UserViewSet,
                    redirect_by_short_id)

router = DefaultRouter()
router.register('users', UserViewSet, basename='users')
router.register('tags', TagViewSet)
router.register('ingredients', IngredientViewSet)
router.register('recipes', RecipeViewSet)

urlpatterns = [
    path('s/<slug:short_id>/',
         redirect_by_short_id,
         name='short-link-redirect'),
    path('', include(router.urls)),
    path('auth/', include('djoser.urls.authtoken')),
]
