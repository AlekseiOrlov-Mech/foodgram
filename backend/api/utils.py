from django.db.models import Exists, OuterRef
from hashids import Hashids

from .models import RecipeIngredient

hashids = Hashids(salt="qwerty", min_length=3)


def encode_recipe_id(recipe_id):
    return hashids.encode(recipe_id)


def decode_short_id(short_id):
    decoded = hashids.decode(short_id)
    return decoded[0] if decoded else None


def recipe_filter_utils(request, queryset, value, model):
    user = request.user
    if user.is_anonymous:
        return queryset.none() if value else queryset
    if value:
        return queryset.filter(
            Exists(model.objects.filter(user=user,
                                        recipe=OuterRef('pk')))
        )
    return queryset.exclude(
        Exists(model.objects.filter(user=user,
                                    recipe=OuterRef('pk')))
    )


def save_ingredients(recipe, ingredients_data, clear_existing=False):
    if clear_existing:
        recipe.recipeingredient_set.all().delete()

    recipe_ingredients = [
        RecipeIngredient(
            recipe=recipe,
            ingredient_id=item['id'],
            amount=item['amount']
        )
        for item in ingredients_data
    ]
    RecipeIngredient.objects.bulk_create(recipe_ingredients)


def is_favorited_or_in_shop_cart(context, model, obj):
    request = context.get('request')
    if not request or not request.user.is_authenticated:
        return False
    return model.objects.filter(
        user=request.user,
        recipe=obj).exists()
