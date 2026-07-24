import logging

from django.db.models import BooleanField, Count, Sum, Value
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect
from django_filters.rest_framework import DjangoFilterBackend
from djoser.views import UserViewSet as DjoserUserViewSet
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.filters import OrderingFilter
from rest_framework.response import Response

from .filters import RecipeFilter
from .models import (CustomUser, FavoriteRecipe, Ingredient, Recipe,
                     ShoppingCart, Subscription, Tag)
from .paginations import RecipePagination
from .permissions import IsAuthorOrReadOnly
from .serializers import (CustomUserSerializer, IngredientSerializer,
                          RecipeIngredient, RecipeReadSerializer,
                          RecipeShortSerializer, RecipeWriteSerializer,
                          TagSerializer, UserAvatarSerializer,
                          UserSubscriptionSerializer)
from .utils import decode_short_id, encode_recipe_id


class UserViewSet(DjoserUserViewSet):
    serializer_class = CustomUserSerializer

    @action(detail=False,
            methods=['put', 'patch', 'delete'],
            url_path='me/avatar',
            permission_classes=[permissions.IsAuthenticated, ])
    def avatar(self, request):
        user = request.user

        if request.method in ['PUT', 'PATCH']:
            partial = request.method == 'PATCH'
            serializer = UserAvatarSerializer(user, data=request.data,
                                              partial=partial)
            serializer.is_valid(raise_exception=True)
            serializer.save()
            return Response(serializer.data, status=status.HTTP_200_OK)

        if user.avatar:
            user.avatar.delete(save=False)
            user.avatar = None
            user.save(update_fields=['avatar'])
            return Response(status=status.HTTP_204_NO_CONTENT)

        return Response({"detail": "No avatar to remove."},
                        status=status.HTTP_404_NOT_FOUND)

    @action(detail=False,
            methods=['get'],
            url_path='subscriptions')
    def subscriptions(self, request):
        user = request.user
        authors = CustomUser.objects.filter(
            id__in=Subscription.objects.filter(
                user=user).values('author_id')).annotate(
            is_subscribed=Value(True, output_field=BooleanField()),
            recipes_count=Count('recipes', distinct=True)
        )
        page = self.paginate_queryset(authors)
        if page is not None:
            serializer = UserSubscriptionSerializer(
                page, many=True, context={'request': request}
            )
            return self.get_paginated_response(serializer.data)
        serializer = UserSubscriptionSerializer(
            authors, many=True, context={'request': request}
        )
        return Response(serializer.data)

    @action(detail=True,
            methods=['post', 'delete'],
            url_path='subscribe',
            permission_classes=[permissions.IsAuthenticated, ])
    def subscribe(self, request, id=id):
        author = get_object_or_404(CustomUser, id=id)
        user = request.user
        if user == author:
            return Response(
                {'detail': 'Нельзя подписаться на самого себя.'},
                status=status.HTTP_400_BAD_REQUEST
            )
        object = Subscription.objects.filter(user=user, author=author)
        if request.method == 'POST':
            if object.exists():
                return Response(
                    {'detail': 'Вы уже подписаны на этого пользователя.'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            Subscription.objects.create(user=user, author=author)
            author_data = CustomUser.objects.filter(pk=author.pk).annotate(
                is_subscribed=Value(True, output_field=BooleanField()),
                recipes_count=Count('recipes', distinct=True)
            ).first()
            serializer = UserSubscriptionSerializer(
                author_data, context={'request': request}
            )
            return Response(serializer.data, status=status.HTTP_201_CREATED)

        if not object.exists():
            return Response(
                {'detail': 'Вы не подписаны на этого пользователя.'},
                status=status.HTTP_400_BAD_REQUEST
            )
        object.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    def get_permissions(self):
        if self.action in ['me', 'avatar', 'subscribe']:
            return [permissions.IsAuthenticated()]
        return [permissions.AllowAny()]

    @action(detail=False,
            methods=['get'],
            permission_classes=[permissions.IsAuthenticated])
    def me(self, request, *args, **kwargs):
        serializer = self.get_serializer(request.user)
        return Response(serializer.data)


class TagViewSet(viewsets.ReadOnlyModelViewSet):
    pagination_class = None
    queryset = Tag.objects.all()
    serializer_class = TagSerializer


class RecipeViewSet(viewsets.ModelViewSet):
    queryset = Recipe.objects.all()
    pagination_class = RecipePagination
    filter_backends = [DjangoFilterBackend, OrderingFilter]
    ordering_fields = ['id', 'name']
    ordering = ['name']
    filterset_class = RecipeFilter
    permission_classes = [IsAuthorOrReadOnly]

    def _handle_relation(self, request, pk, model,
                         already_exists_msg, not_found_msg):
        recipe = self.get_object()
        user = request.user
        item = model.objects.filter(user=user, recipe=recipe)

        if request.method == 'POST':
            if item.exists():
                return Response(
                    {'detail': already_exists_msg},
                    status=status.HTTP_400_BAD_REQUEST
                )
            model.objects.create(user=user, recipe=recipe)
            serializer = RecipeShortSerializer(recipe,
                                               context={'request': request})
            return Response(serializer.data, status=status.HTTP_201_CREATED)

        if not item.exists():
            return Response(
                {'detail': not_found_msg},
                status=status.HTTP_400_BAD_REQUEST
            )
        item.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=['post', 'delete'],
            url_path='favorite',
            permission_classes=[permissions.IsAuthenticated])
    def add_or_delete_favorite(self, request, pk=None):
        return self._handle_relation(
            request, pk,
            model=FavoriteRecipe,
            already_exists_msg='Рецепт уже в избранном.',
            not_found_msg='Рецепт не найден в избранном.'
        )

    @action(detail=True, methods=['post', 'delete'],
            url_path='shopping_cart',
            permission_classes=[permissions.IsAuthenticated])
    def add_or_delete_to_shopping_cart(self, request, pk=None):
        return self._handle_relation(
            request, pk,
            model=ShoppingCart,
            already_exists_msg='Рецепт уже в списке покупок.',
            not_found_msg='Рецепт не найден в списке покупок.'
        )

    @action(detail=False, methods=['get'], url_path='download_shopping_cart')
    def download_shopping_cart(self, request):
        user = request.user
        cart_recipes = ShoppingCart.objects.filter(
            user=user).values_list('recipe_id', flat=True)

        if not cart_recipes:
            return Response(
                {'detail': 'Список покупок пуст.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        ingredients = RecipeIngredient.objects.filter(
            recipe_id__in=cart_recipes
        ).values(
            'ingredient__name',
            'ingredient__measurement_unit'
        ).annotate(total_amount=Sum('amount')).order_by('ingredient__name')

        lines = []
        for item in ingredients:
            name = item['ingredient__name']
            unit = item['ingredient__measurement_unit']
            amount = item['total_amount']
            lines.append(f"{name} ({unit}) – {amount}")

        response = HttpResponse('\n'.join(lines), content_type='text/plain')
        response[
            'Content-Disposition'] = 'attachment; filename="shopping_list.txt"'
        return response

    @action(detail=True, methods=['get'], url_path='get-link')
    def get_short_link(self, request, pk=None):
        recipe = self.get_object()
        short_id = encode_recipe_id(recipe.id)
        base_url = request.build_absolute_uri('/')[:-1]
        short_link = f"{base_url}/s/{short_id}"
        return Response({'short-link': short_link})

    def get_permissions(self):
        if self.action in ['add_to_shopping_cart', 'add_to_favorite']:
            return [permissions.IsAuthenticated()]
        return super().get_permissions()

    def get_serializer_class(self):
        if self.action in ['create', 'update', 'partial_update']:
            return RecipeWriteSerializer
        return RecipeReadSerializer

    def perform_create(self, serializer):
        serializer.save(author=self.request.user)


class IngredientViewSet(viewsets.ReadOnlyModelViewSet):
    pagination_class = None
    queryset = Ingredient.objects.all()
    serializer_class = IngredientSerializer
    search_fields = ('name',)

    filter_backends = [
        DjangoFilterBackend,
    ]
    filterset_fields = ('name',)


# def redirect_by_short_id(request, short_id):
#     recipe_id = decode_short_id(short_id)
#     if recipe_id is None:
#         raise Http404("Неверная короткая ссылка")
#     recipe = get_object_or_404(Recipe, id=recipe_id)

#     return redirect('recipes-detail', pk=recipe.id)
logger = logging.getLogger(__name__)


def redirect_by_short_id(request, short_id):
    logger.info(f"Received short_id: {short_id}")
    recipe_id = decode_short_id(short_id)
    logger.info(f"Decoded recipe_id: {recipe_id}")
    if recipe_id is None:
        raise Http404("Неверная короткая ссылка")
    recipe = get_object_or_404(Recipe, id=recipe_id)
    logger.info(f"Found recipe: {recipe.id}")
    # Временно возвращаем JSON для проверки
    from django.http import JsonResponse
    return JsonResponse({'id': recipe.id, 'name': recipe.name})
