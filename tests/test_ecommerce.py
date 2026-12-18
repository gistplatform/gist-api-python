from __future__ import annotations

from collections.abc import Callable
from typing import Any

import httpx
import pytest
import respx

from gist_api import AsyncList, List
from gist_api.errors import UnprocessableEntityError
from gist_api.resources.ecommerce import AsyncEcommerce, Ecommerce


@pytest.fixture
def ecommerce(mode: str, make_client: Callable[..., Any]) -> Ecommerce | AsyncEcommerce:
    return make_client(access_token="tok").ecommerce


def _expect_invalid(
    run: Callable[[Any], Any],
    calls: list[tuple[Callable[[], Any], str]],
) -> None:
    for call, message in calls:
        with pytest.raises(ValueError) as exc_info:
            run(call())
        assert str(exc_info.value) == message


def _assert_json_body(call: Any, expected: bytes) -> None:
    request = call.request
    assert request.content == expected
    assert request.headers["content-type"] == "application/json"


@pytest.mark.case("CORE-022")
def test_ecommerce_namespace_builds_each_reader_once(
    mode: str,
    ecommerce: Ecommerce | AsyncEcommerce,
) -> None:
    names = ("stores", "customers", "orders", "products", "variants", "categories", "carts")
    for name in names:
        reader = getattr(ecommerce, name)
        assert reader is getattr(ecommerce, name)
        prefix = "AsyncEcommerce" if mode == "async" else "Ecommerce"
        assert type(reader).__name__ == prefix + name.title()
    assert repr(ecommerce) == f"<{type(ecommerce).__name__}>"


@pytest.mark.case("RES-148")
@pytest.mark.operation("ecommerce.stores.list")
def test_stores_list_returns_unpaginated_page(
    mode: str,
    run: Callable[[Any], Any],
    ecommerce: Ecommerce | AsyncEcommerce,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/ecommerce/stores").mock(
        return_value=httpx.Response(
            200,
            json={
                "ecommerce_stores": [{"id": 1, "name": "Shop"}],
                "pages": {},
            },
        )
    )

    page = run(ecommerce.stores.list())

    assert isinstance(page, List if mode == "sync" else AsyncList)
    assert page.to_list() == [{"id": 1, "name": "Shop"}]
    assert page.pages == {}
    assert page.has_next_page is False
    assert len(route.calls) == 1


@pytest.mark.case("RES-149")
@pytest.mark.operation("ecommerce.stores.find")
def test_stores_find_unwraps_ecommerce_store_envelope(
    run: Callable[[Any], Any],
    ecommerce: Ecommerce | AsyncEcommerce,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/ecommerce/stores/1").mock(
        return_value=httpx.Response(200, json={"ecommerce_store": {"id": 1, "name": "Shop"}})
    )

    result = run(ecommerce.stores.find(1))

    assert result == {"id": 1, "name": "Shop"}
    assert len(route.calls) == 1


@pytest.mark.case("RES-150")
@pytest.mark.operation("ecommerce.stores.find")
def test_stores_find_rejects_null_and_dot_store_id(
    run: Callable[[Any], Any],
    ecommerce: Ecommerce | AsyncEcommerce,
    respx_mock: respx.MockRouter,
) -> None:
    _expect_invalid(
        run,
        [
            (lambda: ecommerce.stores.find(None), "store_id is required"),
            (lambda: ecommerce.stores.find("."), "store_id is invalid"),
        ],
    )
    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-151")
@pytest.mark.operation("ecommerce.stores.find")
def test_stores_find_percent_encodes_slashes_in_store_id(
    run: Callable[[Any], Any],
    ecommerce: Ecommerce | AsyncEcommerce,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/ecommerce/stores/s%2F1").mock(
        return_value=httpx.Response(200, json={"ecommerce_store": {"id": "s/1"}})
    )

    result = run(ecommerce.stores.find("s/1"))

    assert result == {"id": "s/1"}
    assert len(route.calls) == 1
    assert route.calls[0].request.url.raw_path == b"/ecommerce/stores/s%2F1"


@pytest.mark.case("RES-152")
@pytest.mark.operation("ecommerce.stores.create")
def test_stores_create_posts_attributes_and_unwraps_envelope(
    run: Callable[[Any], Any],
    ecommerce: Ecommerce | AsyncEcommerce,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post("https://api.getgist.com/ecommerce/stores").mock(
        return_value=httpx.Response(201, json={"ecommerce_store": {"id": 1, "name": "Shop"}})
    )

    result = run(ecommerce.stores.create(name="Shop"))

    assert result == {"id": 1, "name": "Shop"}
    assert len(route.calls) == 1
    _assert_json_body(route.calls[0], b'{"name":"Shop"}')


@pytest.mark.case("RES-152")
@pytest.mark.operation("ecommerce.stores.create")
def test_stores_create_merges_attributes_without_mutating_caller_input(
    run: Callable[[Any], Any],
    ecommerce: Ecommerce | AsyncEcommerce,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post("https://api.getgist.com/ecommerce/stores").mock(
        return_value=httpx.Response(201, json={"ecommerce_store": {"id": 2, "name": "Override"}})
    )
    attrs = {"id": 99, "name": "Original"}

    result = run(ecommerce.stores.create(attrs, name="Override"))

    assert result == {"id": 2, "name": "Override"}
    assert attrs == {"id": 99, "name": "Original"}
    assert len(route.calls) == 1
    _assert_json_body(route.calls[0], b'{"id":99,"name":"Override"}')


@pytest.mark.case("RES-153")
@pytest.mark.operation("ecommerce.stores.create")
def test_stores_create_raises_on_200_errors_body(
    run: Callable[[Any], Any],
    ecommerce: Ecommerce | AsyncEcommerce,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post("https://api.getgist.com/ecommerce/stores").mock(
        return_value=httpx.Response(200, json={"errors": ["x"]})
    )

    with pytest.raises(UnprocessableEntityError):
        run(ecommerce.stores.create(name="Shop"))

    assert len(route.calls) == 1


@pytest.mark.case("RES-154")
@pytest.mark.operation("ecommerce.stores.update")
def test_stores_update_patches_attributes_and_unwraps_envelope(
    run: Callable[[Any], Any],
    ecommerce: Ecommerce | AsyncEcommerce,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.patch("https://api.getgist.com/ecommerce/stores/1").mock(
        return_value=httpx.Response(200, json={"ecommerce_store": {"id": 1, "name": "Renamed"}})
    )

    result = run(ecommerce.stores.update(1, name="Renamed"))

    assert result == {"id": 1, "name": "Renamed"}
    assert len(route.calls) == 1
    _assert_json_body(route.calls[0], b'{"name":"Renamed"}')


@pytest.mark.case("RES-155")
@pytest.mark.operation("ecommerce.stores.update")
def test_stores_update_rejects_null_and_dot_store_id(
    run: Callable[[Any], Any],
    ecommerce: Ecommerce | AsyncEcommerce,
    respx_mock: respx.MockRouter,
) -> None:
    _expect_invalid(
        run,
        [
            (
                lambda: ecommerce.stores.update(None, name="x"),
                "store_id is required",
            ),
            (
                lambda: ecommerce.stores.update(".", name="x"),
                "store_id is invalid",
            ),
        ],
    )
    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-156")
@pytest.mark.operation("ecommerce.customers.find")
def test_customers_find_unwraps_ecommerce_customer_envelope(
    run: Callable[[Any], Any],
    ecommerce: Ecommerce | AsyncEcommerce,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/ecommerce/stores/1/customers/2").mock(
        return_value=httpx.Response(
            200,
            json={
                "ecommerce_customer": {
                    "id": 2,
                    "email_address": "a@example.com",
                }
            },
        )
    )

    result = run(ecommerce.customers.find(1, 2))

    assert result == {"id": 2, "email_address": "a@example.com"}
    assert len(route.calls) == 1


@pytest.mark.case("RES-157")
@pytest.mark.operation("ecommerce.customers.find")
def test_customers_find_percent_encodes_dots_and_at_sign_in_id(
    run: Callable[[Any], Any],
    ecommerce: Ecommerce | AsyncEcommerce,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get(
        "https://api.getgist.com/ecommerce/stores/1/customers/a.b%40shop.com"
    ).mock(
        return_value=httpx.Response(
            200, json={"ecommerce_customer": {"customer_id": "a.b@shop.com"}}
        )
    )

    result = run(ecommerce.customers.find(1, "a.b@shop.com"))

    assert result == {"customer_id": "a.b@shop.com"}
    assert len(route.calls) == 1
    assert (
        route.calls[0].request.url.raw_path == b"/ecommerce/stores/1/customers/a%2Eb%40shop%2Ecom"
    )


@pytest.mark.case("RES-158")
@pytest.mark.operation("ecommerce.customers.find")
def test_customers_find_rejects_null_and_dot_store_id(
    run: Callable[[Any], Any],
    ecommerce: Ecommerce | AsyncEcommerce,
    respx_mock: respx.MockRouter,
) -> None:
    _expect_invalid(
        run,
        [
            (lambda: ecommerce.customers.find(None, 2), "store_id is required"),
            (lambda: ecommerce.customers.find(".", 2), "store_id is invalid"),
        ],
    )
    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-159")
@pytest.mark.operation("ecommerce.customers.find")
def test_customers_find_rejects_null_and_dot_id(
    run: Callable[[Any], Any],
    ecommerce: Ecommerce | AsyncEcommerce,
    respx_mock: respx.MockRouter,
) -> None:
    _expect_invalid(
        run,
        [
            (lambda: ecommerce.customers.find(1, None), "id is required"),
            (lambda: ecommerce.customers.find(1, "."), "id is invalid"),
        ],
    )
    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-160")
@pytest.mark.operation("ecommerce.customers.find")
def test_customers_find_percent_encodes_slashes_in_store_id(
    run: Callable[[Any], Any],
    ecommerce: Ecommerce | AsyncEcommerce,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/ecommerce/stores/s%2F1/customers/2").mock(
        return_value=httpx.Response(200, json={"ecommerce_customer": {"id": 2}})
    )

    result = run(ecommerce.customers.find("s/1", 2))

    assert result == {"id": 2}
    assert len(route.calls) == 1
    assert route.calls[0].request.url.raw_path == b"/ecommerce/stores/s%2F1/customers/2"


@pytest.mark.case("RES-161")
@pytest.mark.operation("ecommerce.customers.find")
def test_customers_find_percent_encodes_slashes_in_id(
    run: Callable[[Any], Any],
    ecommerce: Ecommerce | AsyncEcommerce,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/ecommerce/stores/1/customers/c%2F2").mock(
        return_value=httpx.Response(200, json={"ecommerce_customer": {"id": "c/2"}})
    )

    result = run(ecommerce.customers.find(1, "c/2"))

    assert result == {"id": "c/2"}
    assert len(route.calls) == 1
    assert route.calls[0].request.url.raw_path == b"/ecommerce/stores/1/customers/c%2F2"


@pytest.mark.case("RES-162")
@pytest.mark.operation("ecommerce.customers.create")
def test_customers_create_posts_attributes_and_unwraps_envelope(
    run: Callable[[Any], Any],
    ecommerce: Ecommerce | AsyncEcommerce,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post("https://api.getgist.com/ecommerce/stores/1/customers").mock(
        return_value=httpx.Response(
            201,
            json={
                "ecommerce_customer": {
                    "id": 2,
                    "email_address": "a@example.com",
                }
            },
        )
    )

    result = run(ecommerce.customers.create(1, email_address="a@example.com"))

    assert result == {"id": 2, "email_address": "a@example.com"}
    assert len(route.calls) == 1
    _assert_json_body(route.calls[0], b'{"email_address":"a@example.com"}')


@pytest.mark.case("RES-163")
@pytest.mark.operation("ecommerce.customers.create")
def test_customers_create_rejects_null_and_dot_store_id(
    run: Callable[[Any], Any],
    ecommerce: Ecommerce | AsyncEcommerce,
    respx_mock: respx.MockRouter,
) -> None:
    _expect_invalid(
        run,
        [
            (
                lambda: ecommerce.customers.create(None, email_address="a@example.com"),
                "store_id is required",
            ),
            (
                lambda: ecommerce.customers.create(".", email_address="a@example.com"),
                "store_id is invalid",
            ),
        ],
    )
    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-164")
@pytest.mark.operation("ecommerce.customers.create")
def test_customers_create_raises_on_200_errors_body(
    run: Callable[[Any], Any],
    ecommerce: Ecommerce | AsyncEcommerce,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post("https://api.getgist.com/ecommerce/stores/1/customers").mock(
        return_value=httpx.Response(200, json={"errors": ["x"]})
    )

    with pytest.raises(UnprocessableEntityError):
        run(ecommerce.customers.create(1, email_address="a@example.com"))

    assert len(route.calls) == 1


@pytest.mark.case("RES-165")
@pytest.mark.operation("ecommerce.customers.update")
def test_customers_update_patches_attributes_and_unwraps_envelope(
    run: Callable[[Any], Any],
    ecommerce: Ecommerce | AsyncEcommerce,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.patch("https://api.getgist.com/ecommerce/stores/1/customers/2").mock(
        return_value=httpx.Response(
            200,
            json={
                "ecommerce_customer": {
                    "id": 2,
                    "email_address": "b@example.com",
                }
            },
        )
    )

    result = run(ecommerce.customers.update(1, 2, email_address="b@example.com"))

    assert result == {"id": 2, "email_address": "b@example.com"}
    assert len(route.calls) == 1
    _assert_json_body(route.calls[0], b'{"email_address":"b@example.com"}')


@pytest.mark.case("RES-166")
@pytest.mark.operation("ecommerce.customers.update")
def test_customers_update_rejects_null_and_dot_store_id_or_id(
    run: Callable[[Any], Any],
    ecommerce: Ecommerce | AsyncEcommerce,
    respx_mock: respx.MockRouter,
) -> None:
    _expect_invalid(
        run,
        [
            (
                lambda: ecommerce.customers.update(None, 2, email_address="b@example.com"),
                "store_id is required",
            ),
            (
                lambda: ecommerce.customers.update(".", 2, email_address="b@example.com"),
                "store_id is invalid",
            ),
            (
                lambda: ecommerce.customers.update(1, None, email_address="b@example.com"),
                "id is required",
            ),
            (
                lambda: ecommerce.customers.update(1, ".", email_address="b@example.com"),
                "id is invalid",
            ),
        ],
    )
    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-167")
@pytest.mark.operation("ecommerce.orders.create")
def test_orders_create_posts_attributes_and_unwraps_envelope(
    run: Callable[[Any], Any],
    ecommerce: Ecommerce | AsyncEcommerce,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post("https://api.getgist.com/ecommerce/stores/1/orders").mock(
        return_value=httpx.Response(201, json={"ecommerce_order": {"id": 10, "number": "1001"}})
    )

    result = run(ecommerce.orders.create(1, number="1001"))

    assert result == {"id": 10, "number": "1001"}
    assert len(route.calls) == 1
    _assert_json_body(route.calls[0], b'{"number":"1001"}')


@pytest.mark.case("RES-168")
@pytest.mark.operation("ecommerce.orders.create")
def test_orders_create_rejects_null_and_dot_store_id(
    run: Callable[[Any], Any],
    ecommerce: Ecommerce | AsyncEcommerce,
    respx_mock: respx.MockRouter,
) -> None:
    _expect_invalid(
        run,
        [
            (
                lambda: ecommerce.orders.create(None, number="1001"),
                "store_id is required",
            ),
            (
                lambda: ecommerce.orders.create(".", number="1001"),
                "store_id is invalid",
            ),
        ],
    )
    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-169")
@pytest.mark.operation("ecommerce.orders.create")
def test_orders_create_raises_on_200_errors_body(
    run: Callable[[Any], Any],
    ecommerce: Ecommerce | AsyncEcommerce,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post("https://api.getgist.com/ecommerce/stores/1/orders").mock(
        return_value=httpx.Response(200, json={"errors": ["x"]})
    )

    with pytest.raises(UnprocessableEntityError):
        run(ecommerce.orders.create(1, number="1001"))

    assert len(route.calls) == 1


@pytest.mark.case("RES-170")
@pytest.mark.operation("ecommerce.orders.update")
def test_orders_update_patches_attributes_and_unwraps_envelope(
    run: Callable[[Any], Any],
    ecommerce: Ecommerce | AsyncEcommerce,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.patch("https://api.getgist.com/ecommerce/stores/1/orders/10").mock(
        return_value=httpx.Response(200, json={"ecommerce_order": {"id": 10, "status": "shipped"}})
    )

    result = run(ecommerce.orders.update(1, 10, status="shipped"))

    assert result == {"id": 10, "status": "shipped"}
    assert len(route.calls) == 1
    _assert_json_body(route.calls[0], b'{"status":"shipped"}')


@pytest.mark.case("RES-171")
@pytest.mark.operation("ecommerce.orders.update")
def test_orders_update_rejects_null_and_dot_store_id_or_id(
    run: Callable[[Any], Any],
    ecommerce: Ecommerce | AsyncEcommerce,
    respx_mock: respx.MockRouter,
) -> None:
    _expect_invalid(
        run,
        [
            (
                lambda: ecommerce.orders.update(None, 10, status="shipped"),
                "store_id is required",
            ),
            (
                lambda: ecommerce.orders.update(".", 10, status="shipped"),
                "store_id is invalid",
            ),
            (
                lambda: ecommerce.orders.update(1, None, status="shipped"),
                "id is required",
            ),
            (
                lambda: ecommerce.orders.update(1, ".", status="shipped"),
                "id is invalid",
            ),
        ],
    )
    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-172")
@pytest.mark.operation("ecommerce.orders.update")
def test_orders_update_percent_encodes_slashes_in_store_id_and_id(
    run: Callable[[Any], Any],
    ecommerce: Ecommerce | AsyncEcommerce,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.patch("https://api.getgist.com/ecommerce/stores/s%2F1/orders/o%2F2").mock(
        return_value=httpx.Response(
            200,
            json={
                "ecommerce_order": {
                    "id": "o/2",
                    "status": "shipped",
                }
            },
        )
    )

    result = run(ecommerce.orders.update("s/1", "o/2", status="shipped"))

    assert result == {"id": "o/2", "status": "shipped"}
    assert len(route.calls) == 1
    _assert_json_body(route.calls[0], b'{"status":"shipped"}')
    assert route.calls[0].request.url.raw_path == b"/ecommerce/stores/s%2F1/orders/o%2F2"


@pytest.mark.case("RES-173")
@pytest.mark.operation("ecommerce.products.find")
def test_products_find_unwraps_ecommerce_product_envelope(
    run: Callable[[Any], Any],
    ecommerce: Ecommerce | AsyncEcommerce,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/ecommerce/stores/1/products/3").mock(
        return_value=httpx.Response(200, json={"ecommerce_product": {"id": 3, "title": "Widget"}})
    )

    result = run(ecommerce.products.find(1, 3))

    assert result == {"id": 3, "title": "Widget"}
    assert len(route.calls) == 1


@pytest.mark.case("RES-174")
@pytest.mark.operation("ecommerce.products.find")
def test_products_find_rejects_null_and_dot_store_id_or_id(
    run: Callable[[Any], Any],
    ecommerce: Ecommerce | AsyncEcommerce,
    respx_mock: respx.MockRouter,
) -> None:
    _expect_invalid(
        run,
        [
            (lambda: ecommerce.products.find(None, 3), "store_id is required"),
            (lambda: ecommerce.products.find(".", 3), "store_id is invalid"),
            (lambda: ecommerce.products.find(1, None), "id is required"),
            (lambda: ecommerce.products.find(1, "."), "id is invalid"),
        ],
    )
    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-175")
@pytest.mark.operation("ecommerce.products.find")
def test_products_find_percent_encodes_slashes_in_store_id_and_id(
    run: Callable[[Any], Any],
    ecommerce: Ecommerce | AsyncEcommerce,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/ecommerce/stores/s%2F1/products/p%2F2").mock(
        return_value=httpx.Response(200, json={"ecommerce_product": {"id": "p/2"}})
    )

    result = run(ecommerce.products.find("s/1", "p/2"))

    assert result == {"id": "p/2"}
    assert len(route.calls) == 1
    assert route.calls[0].request.url.raw_path == b"/ecommerce/stores/s%2F1/products/p%2F2"


@pytest.mark.case("RES-176")
@pytest.mark.operation("ecommerce.products.create")
def test_products_create_posts_attributes_and_unwraps_envelope(
    run: Callable[[Any], Any],
    ecommerce: Ecommerce | AsyncEcommerce,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post("https://api.getgist.com/ecommerce/stores/1/products").mock(
        return_value=httpx.Response(201, json={"ecommerce_product": {"id": 3, "title": "Widget"}})
    )

    result = run(ecommerce.products.create(1, title="Widget"))

    assert result == {"id": 3, "title": "Widget"}
    assert len(route.calls) == 1
    _assert_json_body(route.calls[0], b'{"title":"Widget"}')


@pytest.mark.case("RES-177")
@pytest.mark.operation("ecommerce.products.create")
def test_products_create_rejects_null_and_dot_store_id(
    run: Callable[[Any], Any],
    ecommerce: Ecommerce | AsyncEcommerce,
    respx_mock: respx.MockRouter,
) -> None:
    _expect_invalid(
        run,
        [
            (
                lambda: ecommerce.products.create(None, title="Widget"),
                "store_id is required",
            ),
            (
                lambda: ecommerce.products.create(".", title="Widget"),
                "store_id is invalid",
            ),
        ],
    )
    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-178")
@pytest.mark.operation("ecommerce.products.create")
def test_products_create_raises_on_200_errors_body(
    run: Callable[[Any], Any],
    ecommerce: Ecommerce | AsyncEcommerce,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post("https://api.getgist.com/ecommerce/stores/1/products").mock(
        return_value=httpx.Response(200, json={"errors": ["x"]})
    )

    with pytest.raises(UnprocessableEntityError):
        run(ecommerce.products.create(1, title="Widget"))

    assert len(route.calls) == 1


@pytest.mark.case("RES-179")
@pytest.mark.operation("ecommerce.products.update")
def test_products_update_patches_attributes_and_unwraps_envelope(
    run: Callable[[Any], Any],
    ecommerce: Ecommerce | AsyncEcommerce,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.patch("https://api.getgist.com/ecommerce/stores/1/products/3").mock(
        return_value=httpx.Response(200, json={"ecommerce_product": {"id": 3, "title": "Gadget"}})
    )

    result = run(ecommerce.products.update(1, 3, title="Gadget"))

    assert result == {"id": 3, "title": "Gadget"}
    assert len(route.calls) == 1
    _assert_json_body(route.calls[0], b'{"title":"Gadget"}')


@pytest.mark.case("RES-180")
@pytest.mark.operation("ecommerce.products.update")
def test_products_update_rejects_null_and_dot_store_id_or_id(
    run: Callable[[Any], Any],
    ecommerce: Ecommerce | AsyncEcommerce,
    respx_mock: respx.MockRouter,
) -> None:
    _expect_invalid(
        run,
        [
            (
                lambda: ecommerce.products.update(None, 3, title="Gadget"),
                "store_id is required",
            ),
            (
                lambda: ecommerce.products.update(".", 3, title="Gadget"),
                "store_id is invalid",
            ),
            (
                lambda: ecommerce.products.update(1, None, title="Gadget"),
                "id is required",
            ),
            (
                lambda: ecommerce.products.update(1, ".", title="Gadget"),
                "id is invalid",
            ),
        ],
    )
    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-181")
@pytest.mark.operation("ecommerce.variants.find")
def test_variants_find_unwraps_ecommerce_product_variant_envelope(
    run: Callable[[Any], Any],
    ecommerce: Ecommerce | AsyncEcommerce,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/ecommerce/stores/1/products/2/variants/3").mock(
        return_value=httpx.Response(
            200,
            json={"ecommerce_product_variant": {"id": 3, "sku": "SKU-1"}},
        )
    )

    result = run(ecommerce.variants.find(1, 2, 3))

    assert result == {"id": 3, "sku": "SKU-1"}
    assert len(route.calls) == 1


@pytest.mark.case("RES-182")
@pytest.mark.operation("ecommerce.variants.find")
def test_variants_find_rejects_null_and_dot_store_product_or_id(
    run: Callable[[Any], Any],
    ecommerce: Ecommerce | AsyncEcommerce,
    respx_mock: respx.MockRouter,
) -> None:
    _expect_invalid(
        run,
        [
            (lambda: ecommerce.variants.find(None, 2, 3), "store_id is required"),
            (lambda: ecommerce.variants.find(".", 2, 3), "store_id is invalid"),
            (lambda: ecommerce.variants.find(1, None, 3), "product_id is required"),
            (lambda: ecommerce.variants.find(1, ".", 3), "product_id is invalid"),
            (lambda: ecommerce.variants.find(1, 2, None), "id is required"),
            (lambda: ecommerce.variants.find(1, 2, "."), "id is invalid"),
        ],
    )
    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-183")
@pytest.mark.operation("ecommerce.variants.find")
def test_variants_find_percent_encodes_slashes_in_all_ids(
    run: Callable[[Any], Any],
    ecommerce: Ecommerce | AsyncEcommerce,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get(
        "https://api.getgist.com/ecommerce/stores/s%2F1/products/p%2F2/variants/v%2F3"
    ).mock(return_value=httpx.Response(200, json={"ecommerce_product_variant": {"id": "v/3"}}))

    result = run(ecommerce.variants.find("s/1", "p/2", "v/3"))

    assert result == {"id": "v/3"}
    assert len(route.calls) == 1
    assert (
        route.calls[0].request.url.raw_path
        == b"/ecommerce/stores/s%2F1/products/p%2F2/variants/v%2F3"
    )


@pytest.mark.case("RES-184")
@pytest.mark.operation("ecommerce.variants.create")
def test_variants_create_posts_attributes_and_unwraps_envelope(
    run: Callable[[Any], Any],
    ecommerce: Ecommerce | AsyncEcommerce,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post("https://api.getgist.com/ecommerce/stores/1/products/2/variants").mock(
        return_value=httpx.Response(
            201,
            json={"ecommerce_product_variant": {"id": 3, "sku": "SKU-1"}},
        )
    )

    result = run(ecommerce.variants.create(1, 2, sku="SKU-1"))

    assert result == {"id": 3, "sku": "SKU-1"}
    assert len(route.calls) == 1
    _assert_json_body(route.calls[0], b'{"sku":"SKU-1"}')


@pytest.mark.case("RES-185")
@pytest.mark.operation("ecommerce.variants.create")
def test_variants_create_rejects_null_and_dot_store_id_or_product_id(
    run: Callable[[Any], Any],
    ecommerce: Ecommerce | AsyncEcommerce,
    respx_mock: respx.MockRouter,
) -> None:
    _expect_invalid(
        run,
        [
            (
                lambda: ecommerce.variants.create(None, 2, sku="SKU-1"),
                "store_id is required",
            ),
            (
                lambda: ecommerce.variants.create(".", 2, sku="SKU-1"),
                "store_id is invalid",
            ),
            (
                lambda: ecommerce.variants.create(1, None, sku="SKU-1"),
                "product_id is required",
            ),
            (
                lambda: ecommerce.variants.create(1, ".", sku="SKU-1"),
                "product_id is invalid",
            ),
        ],
    )
    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-186")
@pytest.mark.operation("ecommerce.variants.create")
def test_variants_create_raises_on_200_errors_body(
    run: Callable[[Any], Any],
    ecommerce: Ecommerce | AsyncEcommerce,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post("https://api.getgist.com/ecommerce/stores/1/products/2/variants").mock(
        return_value=httpx.Response(200, json={"errors": ["x"]})
    )

    with pytest.raises(UnprocessableEntityError):
        run(ecommerce.variants.create(1, 2, sku="SKU-1"))

    assert len(route.calls) == 1


@pytest.mark.case("RES-187")
@pytest.mark.operation("ecommerce.variants.update")
def test_variants_update_patches_attributes_and_unwraps_envelope(
    run: Callable[[Any], Any],
    ecommerce: Ecommerce | AsyncEcommerce,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.patch(
        "https://api.getgist.com/ecommerce/stores/1/products/2/variants/3"
    ).mock(
        return_value=httpx.Response(
            200,
            json={
                "ecommerce_product_variant": {
                    "id": 3,
                    "price": "19.99",
                }
            },
        )
    )

    result = run(ecommerce.variants.update(1, 2, 3, price="19.99"))

    assert result == {"id": 3, "price": "19.99"}
    assert len(route.calls) == 1
    _assert_json_body(route.calls[0], b'{"price":"19.99"}')


@pytest.mark.case("RES-188")
@pytest.mark.operation("ecommerce.variants.update")
def test_variants_update_rejects_null_and_dot_all_ids(
    run: Callable[[Any], Any],
    ecommerce: Ecommerce | AsyncEcommerce,
    respx_mock: respx.MockRouter,
) -> None:
    _expect_invalid(
        run,
        [
            (
                lambda: ecommerce.variants.update(None, 2, 3, price="19.99"),
                "store_id is required",
            ),
            (
                lambda: ecommerce.variants.update(".", 2, 3, price="19.99"),
                "store_id is invalid",
            ),
            (
                lambda: ecommerce.variants.update(1, None, 3, price="19.99"),
                "product_id is required",
            ),
            (
                lambda: ecommerce.variants.update(1, ".", 3, price="19.99"),
                "product_id is invalid",
            ),
            (
                lambda: ecommerce.variants.update(1, 2, None, price="19.99"),
                "id is required",
            ),
            (
                lambda: ecommerce.variants.update(1, 2, ".", price="19.99"),
                "id is invalid",
            ),
        ],
    )
    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-189")
@pytest.mark.operation("ecommerce.categories.find")
def test_categories_find_unwraps_ecommerce_category_envelope(
    run: Callable[[Any], Any],
    ecommerce: Ecommerce | AsyncEcommerce,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/ecommerce/stores/1/categories/2").mock(
        return_value=httpx.Response(200, json={"ecommerce_category": {"id": 2, "name": "Sale"}})
    )

    result = run(ecommerce.categories.find(1, 2))

    assert result == {"id": 2, "name": "Sale"}
    assert len(route.calls) == 1


@pytest.mark.case("RES-190")
@pytest.mark.operation("ecommerce.categories.find")
def test_categories_find_rejects_null_and_dot_store_id_or_id(
    run: Callable[[Any], Any],
    ecommerce: Ecommerce | AsyncEcommerce,
    respx_mock: respx.MockRouter,
) -> None:
    _expect_invalid(
        run,
        [
            (lambda: ecommerce.categories.find(None, 2), "store_id is required"),
            (lambda: ecommerce.categories.find(".", 2), "store_id is invalid"),
            (lambda: ecommerce.categories.find(1, None), "id is required"),
            (lambda: ecommerce.categories.find(1, "."), "id is invalid"),
        ],
    )
    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-191")
@pytest.mark.operation("ecommerce.categories.find")
def test_categories_find_percent_encodes_slashes_in_id(
    run: Callable[[Any], Any],
    ecommerce: Ecommerce | AsyncEcommerce,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/ecommerce/stores/1/categories/c%2F2").mock(
        return_value=httpx.Response(200, json={"ecommerce_category": {"id": "c/2"}})
    )

    result = run(ecommerce.categories.find(1, "c/2"))

    assert result == {"id": "c/2"}
    assert len(route.calls) == 1
    assert route.calls[0].request.url.raw_path == b"/ecommerce/stores/1/categories/c%2F2"


@pytest.mark.case("RES-192")
@pytest.mark.operation("ecommerce.categories.create")
def test_categories_create_posts_attributes_and_unwraps_envelope(
    run: Callable[[Any], Any],
    ecommerce: Ecommerce | AsyncEcommerce,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post("https://api.getgist.com/ecommerce/stores/1/categories").mock(
        return_value=httpx.Response(201, json={"ecommerce_category": {"id": 2, "name": "Sale"}})
    )

    result = run(ecommerce.categories.create(1, name="Sale"))

    assert result == {"id": 2, "name": "Sale"}
    assert len(route.calls) == 1
    _assert_json_body(route.calls[0], b'{"name":"Sale"}')


@pytest.mark.case("RES-193")
@pytest.mark.operation("ecommerce.categories.create")
def test_categories_create_rejects_null_and_dot_store_id(
    run: Callable[[Any], Any],
    ecommerce: Ecommerce | AsyncEcommerce,
    respx_mock: respx.MockRouter,
) -> None:
    _expect_invalid(
        run,
        [
            (
                lambda: ecommerce.categories.create(None, name="Sale"),
                "store_id is required",
            ),
            (
                lambda: ecommerce.categories.create(".", name="Sale"),
                "store_id is invalid",
            ),
        ],
    )
    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-194")
@pytest.mark.operation("ecommerce.categories.create")
def test_categories_create_raises_on_200_errors_body(
    run: Callable[[Any], Any],
    ecommerce: Ecommerce | AsyncEcommerce,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post("https://api.getgist.com/ecommerce/stores/1/categories").mock(
        return_value=httpx.Response(200, json={"errors": ["x"]})
    )

    with pytest.raises(UnprocessableEntityError):
        run(ecommerce.categories.create(1, name="Sale"))

    assert len(route.calls) == 1


@pytest.mark.case("RES-195")
@pytest.mark.operation("ecommerce.categories.update")
def test_categories_update_patches_attributes_and_unwraps_envelope(
    run: Callable[[Any], Any],
    ecommerce: Ecommerce | AsyncEcommerce,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.patch("https://api.getgist.com/ecommerce/stores/1/categories/2").mock(
        return_value=httpx.Response(
            200, json={"ecommerce_category": {"id": 2, "name": "Clearance"}}
        )
    )

    result = run(ecommerce.categories.update(1, 2, name="Clearance"))

    assert result == {"id": 2, "name": "Clearance"}
    assert len(route.calls) == 1
    _assert_json_body(route.calls[0], b'{"name":"Clearance"}')


@pytest.mark.case("RES-196")
@pytest.mark.operation("ecommerce.categories.update")
def test_categories_update_rejects_null_and_dot_store_id_or_id(
    run: Callable[[Any], Any],
    ecommerce: Ecommerce | AsyncEcommerce,
    respx_mock: respx.MockRouter,
) -> None:
    _expect_invalid(
        run,
        [
            (
                lambda: ecommerce.categories.update(None, 2, name="Clearance"),
                "store_id is required",
            ),
            (
                lambda: ecommerce.categories.update(".", 2, name="Clearance"),
                "store_id is invalid",
            ),
            (
                lambda: ecommerce.categories.update(1, None, name="Clearance"),
                "id is required",
            ),
            (
                lambda: ecommerce.categories.update(1, ".", name="Clearance"),
                "id is invalid",
            ),
        ],
    )
    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-197")
@pytest.mark.operation("ecommerce.carts.create")
def test_carts_create_posts_attributes_and_unwraps_envelope(
    run: Callable[[Any], Any],
    ecommerce: Ecommerce | AsyncEcommerce,
    respx_mock: respx.MockRouter,
) -> None:
    line_items = [{"sku": "SKU-1", "quantity": 1}]
    route = respx_mock.post("https://api.getgist.com/ecommerce/stores/1/customers/2/cart").mock(
        return_value=httpx.Response(
            201,
            json={
                "ecommerce_cart": {
                    "customer_id": 2,
                    "line_items": line_items,
                }
            },
        )
    )

    result = run(ecommerce.carts.create(1, 2, line_items=line_items))

    assert result == {"customer_id": 2, "line_items": line_items}
    assert len(route.calls) == 1
    _assert_json_body(route.calls[0], b'{"line_items":[{"sku":"SKU-1","quantity":1}]}')


@pytest.mark.case("RES-198")
@pytest.mark.operation("ecommerce.carts.create")
def test_carts_create_rejects_null_and_dot_store_id_or_customer_id(
    run: Callable[[Any], Any],
    ecommerce: Ecommerce | AsyncEcommerce,
    respx_mock: respx.MockRouter,
) -> None:
    _expect_invalid(
        run,
        [
            (
                lambda: ecommerce.carts.create(None, 2, line_items=[]),
                "store_id is required",
            ),
            (
                lambda: ecommerce.carts.create(".", 2, line_items=[]),
                "store_id is invalid",
            ),
            (
                lambda: ecommerce.carts.create(1, None, line_items=[]),
                "customer_id is required",
            ),
            (
                lambda: ecommerce.carts.create(1, ".", line_items=[]),
                "customer_id is invalid",
            ),
        ],
    )
    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-199")
@pytest.mark.operation("ecommerce.carts.create")
def test_carts_create_percent_encodes_slashes_in_store_id_and_customer_id(
    run: Callable[[Any], Any],
    ecommerce: Ecommerce | AsyncEcommerce,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post(
        "https://api.getgist.com/ecommerce/stores/s%2F1/customers/c%2F2/cart"
    ).mock(return_value=httpx.Response(201, json={"ecommerce_cart": {"customer_id": "c/2"}}))

    result = run(ecommerce.carts.create("s/1", "c/2", line_items=[]))

    assert result == {"customer_id": "c/2"}
    assert len(route.calls) == 1
    _assert_json_body(route.calls[0], b'{"line_items":[]}')
    assert route.calls[0].request.url.raw_path == b"/ecommerce/stores/s%2F1/customers/c%2F2/cart"


@pytest.mark.case("RES-200")
@pytest.mark.operation("ecommerce.carts.delete")
def test_carts_delete_unwraps_ecommerce_cart_without_request_body(
    run: Callable[[Any], Any],
    ecommerce: Ecommerce | AsyncEcommerce,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.delete("https://api.getgist.com/ecommerce/stores/1/customers/2/cart").mock(
        return_value=httpx.Response(
            200,
            json={"ecommerce_cart": {"customer_id": 2, "deleted": True}},
        )
    )

    result = run(ecommerce.carts.delete(1, 2))

    assert result == {"customer_id": 2, "deleted": True}
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert request.content == b""
    assert "content-type" not in request.headers


@pytest.mark.case("RES-201")
@pytest.mark.operation("ecommerce.carts.delete")
def test_carts_delete_rejects_null_and_dot_store_id_or_customer_id(
    run: Callable[[Any], Any],
    ecommerce: Ecommerce | AsyncEcommerce,
    respx_mock: respx.MockRouter,
) -> None:
    _expect_invalid(
        run,
        [
            (lambda: ecommerce.carts.delete(None, 2), "store_id is required"),
            (lambda: ecommerce.carts.delete(".", 2), "store_id is invalid"),
            (lambda: ecommerce.carts.delete(1, None), "customer_id is required"),
            (lambda: ecommerce.carts.delete(1, "."), "customer_id is invalid"),
        ],
    )
    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-202")
@pytest.mark.operation("ecommerce.carts.delete")
def test_carts_delete_raises_on_200_errors_body(
    run: Callable[[Any], Any],
    ecommerce: Ecommerce | AsyncEcommerce,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.delete("https://api.getgist.com/ecommerce/stores/1/customers/2/cart").mock(
        return_value=httpx.Response(200, json={"errors": ["x"]})
    )

    with pytest.raises(UnprocessableEntityError):
        run(ecommerce.carts.delete(1, 2))

    assert len(route.calls) == 1
