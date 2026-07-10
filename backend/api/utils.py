from hashids import Hashids

hashids = Hashids(salt="qwerty", min_length=3)


def encode_recipe_id(recipe_id):
    return hashids.encode(recipe_id)


def decode_short_id(short_id):
    decoded = hashids.decode(short_id)
    return decoded[0] if decoded else None
