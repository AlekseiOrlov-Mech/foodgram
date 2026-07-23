from django_filters import rest_framework as filters

from .models import CustomUser, FavoriteRecipe, Recipe, ShoppingCart
from .utils import recipe_filter_utils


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
        return recipe_filter_utils(queryset=queryset,
                                   request=self.request,
                                   value=value,
                                   model=ShoppingCart)

    def filter_favorited(self, queryset, name, value):
        return recipe_filter_utils(queryset=queryset,
                                   request=self.request,
                                   value=value,
                                   model=FavoriteRecipe)
