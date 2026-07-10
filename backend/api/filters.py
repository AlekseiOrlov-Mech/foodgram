from django.db.models import Exists, OuterRef
from django_filters import rest_framework as filters

from .models import CustomUser, FavoriteRecipes, Recipe, ShoppingCart


class RecipeFilter(filters.FilterSet):
    tags = filters.CharFilter(method='filter_tags')
    author = filters.NumberFilter(method='filter_author')
    is_in_shopping_cart = filters.BooleanFilter(method='filter_shopping_cart')
    is_favorited = filters.BooleanFilter(method='filter_favorited')

    class Meta:
        model = Recipe
        fields = ['author', 'tags', 'is_in_shopping_cart', 'is_favorited']

    def filter_author(self, queryset, name, value):
        if value is None:
            return queryset
        if not CustomUser.objects.filter(id=value).exists():
            return queryset.none()
        return queryset.filter(author_id=value)

    def filter_tags(self, queryset, name, value):
        tags_list = self.request.query_params.getlist('tags')
        if tags_list:
            return queryset.filter(tags__slug__in=tags_list).distinct()
        return queryset

    def filter_shopping_cart(self, queryset, name, value):
        user = self.request.user
        if user.is_anonymous:
            return queryset.none() if value else queryset
        if value:
            return queryset.filter(
                Exists(ShoppingCart.objects.filter(user=user,
                                                   recipe=OuterRef('pk')))
            )
        return queryset.exclude(
            Exists(ShoppingCart.objects.filter(user=user,
                                               recipe=OuterRef('pk')))
        )

    def filter_favorited(self, queryset, name, value):
        user = self.request.user
        if user.is_anonymous:
            return queryset.none() if value else queryset
        if value:
            return queryset.filter(
                Exists(FavoriteRecipes.objects.filter(user=user,
                                                      recipe=OuterRef('pk')))
            )
        return queryset.exclude(
            Exists(FavoriteRecipes.objects.filter(user=user,
                                                  recipe=OuterRef('pk')))
        )
