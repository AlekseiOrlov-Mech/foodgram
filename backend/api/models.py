from django.contrib.auth.models import AbstractUser
from django.db import models

UNIT_CHOICES = [
    ('g', 'грамм'),
    ('kg', 'килограмм'),
    ('ml', 'миллилитр'),
    ('l', 'литр'),
    ('pcs', 'штук'),
]


class CustomUser(AbstractUser):
    email = models.EmailField(unique=True)
    avatar = models.ImageField(
        upload_to='CustomUser/avatars',
        blank=True,
        null=True
    )
    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['username']


class Tag(models.Model):
    name = models.CharField(max_length=200)
    slug = models.SlugField(max_length=200)

    class Meta:
        verbose_name = "Тег"
        verbose_name_plural = "Теги"


class Ingredient(models.Model):
    name = models.CharField('название', max_length=100, unique=True)
    measurement_unit = models.CharField(
        'единица измерения',
        max_length=10,
        choices=UNIT_CHOICES)

    class Meta:
        verbose_name = "Ингредиент"
        verbose_name_plural = "Ингредиенты"


class Recipe(models.Model):
    author = models.ForeignKey(
        CustomUser, on_delete=models.CASCADE, related_name='recipes')
    name = models.CharField(max_length=200)
    image = models.ImageField(upload_to='Recipe/images')
    text = models.TextField()
    ingredients = models.ManyToManyField(
        Ingredient,
        through='RecipeIngredient',
        related_name='recipes',
        verbose_name='ингридиенты')
    tags = models.ManyToManyField(Tag,
                                  related_name='recipes',
                                  verbose_name='теги')
    cooking_time = models.PositiveIntegerField(
        default=30,
        help_text='Укажите время в минутах (целое число)'
    )

    class Meta:
        verbose_name = "Рецепт"
        verbose_name_plural = "Рецепты"


class RecipeIngredient(models.Model):
    recipe = models.ForeignKey(
        Recipe, on_delete=models.CASCADE)
    ingredient = models.ForeignKey(
        Ingredient, on_delete=models.CASCADE)
    amount = models.DecimalField(
        'количество', max_digits=10, decimal_places=2)

    class Meta:
        unique_together = ('recipe', 'ingredient')
        verbose_name = "Ингредиент в рецепте"
        verbose_name_plural = "Ингредиенты в рецепте"

    def __str__(self):
        return f"{self.amount} {self.ingredient.measurement_unit} \
            {self.ingredient.name}"


class Subscription(models.Model):
    user = models.ForeignKey(
        CustomUser,
        on_delete=models.CASCADE,
        related_name='subscriptions'
    )
    author = models.ForeignKey(
        CustomUser,
        on_delete=models.CASCADE,
        related_name='subscribers'
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['user', 'author'],
                name='unique_subscription'
            )
        ]
        verbose_name = "Подписка"
        verbose_name_plural = "Подписки"

    def __str__(self):
        return f"{self.user} подписан на {self.author}"


class FavoriteRecipes(models.Model):
    user = models.ForeignKey(
        CustomUser,
        on_delete=models.CASCADE,
        related_name='recipe_subsribers'
    )
    recipe = models.ForeignKey(
        Recipe,
        on_delete=models.CASCADE,
        related_name='favorite_recipes'
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['user', 'recipe'],
                name='unique_favorite'
            )
        ]
        verbose_name = "Избранный рецепт"
        verbose_name_plural = "Избранные рецепты"

    def __str__(self):
        return f"{self.user} добавил в избранное {self.recipe}"


# class Follow(models.Model):
#     user = models.ForeignKey(
#         CustomUser, on_delete=models.CASCADE, related_name='follower')
#     following = models.ForeignKey(
#         CustomUser, on_delete=models.CASCADE, related_name='followed_by')

#     class Meta:
#         constraints = [
#             models.UniqueConstraint(
#                 fields=['user', 'following'],
#                 name='unique_user_following'
#             )
#         ]


class ShoppingCart(models.Model):
    user = models.ForeignKey(CustomUser,
                             verbose_name="Список покупок",
                             on_delete=models.CASCADE)
    recipe = models.ForeignKey(Recipe,
                               verbose_name='Рецепт',
                               on_delete=models.CASCADE)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['user', 'recipe'],
                                    name='unique_cart_recipe')
        ]
        verbose_name = "Список покупок"
        verbose_name_plural = "Списки покупок"

    def __str__(self):
        return self.name
