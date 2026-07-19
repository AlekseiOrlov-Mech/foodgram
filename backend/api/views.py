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
from .models import (CustomUser, FavoriteRecipes, Ingredient, Recipe,
                     ShoppingCart, Subscription, Tag)
from .paginations import RecipePagination
from .permissions import IsAuthorOrReadOnly
from .serializers import (CustomUserSerializer, IngredientSerializer,
                          RecipeIngredient, RecipeReadSerializer,
                          RecipeShortSerializer, RecipeWriteSerializer,
                          TagSerializer, UserAvatarSerializer,
                          UserSubscriptionSerializer)
from .utils import decode_short_id, encode_recipe_id


class AvatarUserViewSet(viewsets.ViewSet):
    permission_classes = [permissions.IsAuthenticated]

    @action(detail=False, methods=['put', 'patch', 'delete'],)
    def avatar(self, request):
        user = request.user

        if request.method in ['PUT', 'PATCH']:
            partial = request.method == 'PATCH'
            serializer = UserAvatarSerializer(user,
                                              data=request.data,
                                              partial=partial)
            if serializer.is_valid():
                serializer.save()
                return Response(serializer.data, status=status.HTTP_200_OK)
            return Response(serializer.errors,
                            status=status.HTTP_400_BAD_REQUEST)

        elif request.method == 'DELETE':
            if user.avatar:
                user.avatar.delete(save=False)
                user.avatar = None
                user.save(update_fields=['avatar'])
                return Response(status=status.HTTP_204_NO_CONTENT)
            return Response({"detail": "No avatar to remove."},
                            status=status.HTTP_404_NOT_FOUND)


class UserViewSet(DjoserUserViewSet):
    serializer_class = CustomUserSerializer

    @action(detail=False, methods=['get'], url_path='subscriptions')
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

    @action(detail=True, methods=['post', 'delete'], url_path='subscribe')
    def subscribe(self, request, id=id):
        author = get_object_or_404(CustomUser, id=id)
        user = request.user
        if not user.is_authenticated:
            return Response(status=status.HTTP_401_UNAUTHORIZED)
        if request.method == 'POST':
            if user == author:
                return Response(
                    {'detail': 'Нельзя подписаться на самого себя.'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            if Subscription.objects.filter(user=user, author=author).exists():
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

        elif request.method == 'DELETE':
            follow = Subscription.objects.filter(user=user, author=author)
            if not follow.exists():
                return Response(
                    {'detail': 'Вы не подписаны на этого пользователя.'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            follow.delete()
            return Response(status=status.HTTP_204_NO_CONTENT)

    def get_permissions(self):
        if self.action == 'me':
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

    @action(detail=True, methods=['post', 'delete'], url_path='favorite')
    def add_to_favorite(self, request, pk=id):
        recipe = self.get_object()
        user = self.request.user
        if not user.is_authenticated:
            return Response(status=status.HTTP_401_UNAUTHORIZED)
        if request.method == 'POST':
            if FavoriteRecipes.objects.filter(
                    user=user,
                    recipe=recipe).exists():
                return Response(
                    {'detail': 'Рецепт уже в избранном.'},
                    status=status.HTTP_400_BAD_REQUEST)
            item = FavoriteRecipes.objects.create(user=user, recipe=recipe)

            serializer = RecipeShortSerializer(recipe,
                                               context={'request': request})
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        elif request.method == 'DELETE':
            item = FavoriteRecipes.objects.filter(user=user, recipe=recipe)
            if not item.exists():
                return Response(
                    {'detail': 'Рецепт не найден.'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            item.delete()
            return Response(status=status.HTTP_204_NO_CONTENT)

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

    @action(detail=True, methods=['post', 'delete'], url_path='shopping_cart')
    def add_to_shopping_cart(self, request, pk=id):
        recipe = self.get_object()
        user = self.request.user
        if not user.is_authenticated:
            return Response(status=status.HTTP_401_UNAUTHORIZED)
        if request.method == 'POST':
            if ShoppingCart.objects.filter(user=user, recipe=recipe).exists():
                return Response(
                    {'detail': 'Рецепт уже в списке покупок.'},
                    status=status.HTTP_400_BAD_REQUEST)
            item = ShoppingCart.objects.create(user=user, recipe=recipe)

            serializer = RecipeShortSerializer(recipe,
                                               context={'request': request})
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        elif request.method == 'DELETE':
            item = ShoppingCart.objects.filter(user=user, recipe=recipe)
            if not item.exists():
                return Response(
                    {'detail': 'Рецепт не найден.'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            item.delete()
            return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=['get'], url_path='get-link')
    def get_short_link(self, request, pk=None):
        recipe = self.get_object()
        short_id = encode_recipe_id(recipe.id)
        # Формируем абсолютный URL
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

    def create(self, request, *args, **kwargs):
        write_serializer = self.get_serializer(data=request.data)
        write_serializer.is_valid(raise_exception=True)
        self.perform_create(write_serializer)
        instance = write_serializer.instance
        read_serializer = RecipeReadSerializer(
            instance,
            context=self.get_serializer_context())
        return Response(read_serializer.data, status=status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop('partial', False)
        instance = self.get_object()
        write_serializer = self.get_serializer(instance, data=request.data,
                                               partial=partial)
        write_serializer.is_valid(raise_exception=True)
        self.perform_update(write_serializer)
        read_serializer = RecipeReadSerializer(
            instance,
            context=self.get_serializer_context())
        return Response(read_serializer.data)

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


def redirect_by_short_id(request, short_id):
    recipe_id = decode_short_id(short_id)
    if recipe_id is None:
        raise Http404("Неверная короткая ссылка")
    recipe = get_object_or_404(Recipe, id=recipe_id)

    return redirect('recipe-detail', pk=recipe.id)
