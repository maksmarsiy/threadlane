"""Документация шести операций и технической выдачи изображений."""

from app.main import app


def test_response_models_examples_and_security() -> None:
    schema = app.openapi()
    models = schema["components"]["schemas"]
    common = {"200", "401", "405", "413", "422", "500"}
    operations = [
        ("get", "/api/tweets", "FeedResponse", set[str]()),
        ("post", "/api/tweets", "TweetCreated", {"400", "403", "404", "409"}),
        ("delete", "/api/tweets/{id}", "SuccessResponse", {"403", "404"}),
        ("post", "/api/tweets/{id}/likes", "SuccessResponse", {"404"}),
        ("delete", "/api/tweets/{id}/likes", "SuccessResponse", {"404"}),
        ("post", "/api/medias", "MediaCreated", {"400", "415"}),
    ]
    for method, path, model, errors in operations:
        operation = schema["paths"][path][method]
        assert operation["security"] == [{"ApiKey": []}]
        assert operation["responses"].keys() == common | errors
        for status, response in operation["responses"].items():
            media = response["content"]["application/json"]
            expected = model if status == "200" else "ErrorResponse"
            assert media["schema"]["$ref"] == f"#/components/schemas/{expected}"
            if status == "200":
                assert models[model]["examples"][0]["result"] is True
            else:
                example = media["example"]
                assert example["result"] is False
                assert example["error_type"] and example["error_message"]


def test_upload_tweet_and_pagination_schemas() -> None:
    schema = app.openapi()
    paths = schema["paths"]
    models = schema["components"]["schemas"]
    upload = paths["/api/medias"]["post"]["requestBody"]
    body = upload["content"]["multipart/form-data"]["schema"]
    form = models[body["$ref"].split("/")[-1]]
    assert form["required"] == ["file"]
    assert form["properties"]["file"]["format"] == "binary"
    tweets = paths["/api/tweets"]
    create = tweets["post"]["requestBody"]["content"]["application/json"]
    assert create["schema"]["$ref"] == "#/components/schemas/TweetCreate"
    payload = models["TweetCreate"]
    assert payload["required"] == ["tweet_data"]
    assert payload["properties"]["tweet_data"]["maxLength"] == 4096
    ids = payload["properties"]["tweet_media_ids"]
    assert ids["maxItems"] == 4 and ids["uniqueItems"]
    assert {p["name"] for p in tweets["get"]["parameters"]} == {"offset", "limit"}


def test_image_access_documented_without_api_key() -> None:
    operation = app.openapi()["paths"]["/media/{token}"]["get"]
    assert not operation.get("security")
    success = operation["responses"]["200"]
    assert success["content"].keys() == {"image/png", "image/jpeg", "image/webp"}
    assert success["headers"].keys() == {"X-Content-Type-Options", "Cache-Control"}
    for status in ["403", "404", "405", "413", "422", "500"]:
        media = operation["responses"][status]["content"]["application/json"]
        assert media["schema"]["$ref"] == "#/components/schemas/ErrorResponse"
