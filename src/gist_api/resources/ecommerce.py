from __future__ import annotations

from collections.abc import Mapping
from typing import Any, cast

from ..helpers import merge_attributes, path, require_id
from ..list import AsyncList, List
from ..transport import AsyncTransport, Transport
from .base import AsyncBaseResource, BaseResource

__all__ = [
    "AsyncEcommerce",
    "AsyncEcommerceCarts",
    "AsyncEcommerceCategories",
    "AsyncEcommerceCustomers",
    "AsyncEcommerceOrders",
    "AsyncEcommerceProducts",
    "AsyncEcommerceStores",
    "AsyncEcommerceVariants",
    "Ecommerce",
    "EcommerceCarts",
    "EcommerceCategories",
    "EcommerceCustomers",
    "EcommerceOrders",
    "EcommerceProducts",
    "EcommerceStores",
    "EcommerceVariants",
]


def _store_path(store_id: object, *segments: object) -> str:
    return path("ecommerce", "stores", require_id(store_id, "store_id"), *segments)


def _store_record_path(store_id: object, collection: str, id: object) -> str:
    store = require_id(store_id, "store_id")
    return path("ecommerce", "stores", store, collection, require_id(id))


def _product_variants_path(store_id: object, product_id: object) -> str:
    store = require_id(store_id, "store_id")
    product = require_id(product_id, "product_id")
    return path("ecommerce", "stores", store, "products", product, "variants")


def _product_variant_path(store_id: object, product_id: object, id: object) -> str:
    store = require_id(store_id, "store_id")
    product = require_id(product_id, "product_id")
    return path("ecommerce", "stores", store, "products", product, "variants", require_id(id))


def _customer_cart_path(store_id: object, customer_id: object) -> str:
    store = require_id(store_id, "store_id")
    return path(
        "ecommerce",
        "stores",
        store,
        "customers",
        require_id(customer_id, "customer_id"),
        "cart",
    )


class EcommerceStores(BaseResource):
    def list(self) -> List:
        return self._list("/ecommerce/stores", "ecommerce_stores")

    def find(self, store_id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._get(_store_path(store_id), envelope="ecommerce_store"),
        )

    def create(
        self,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._post(
                "/ecommerce/stores",
                merge_attributes(attrs, kwargs),
                envelope="ecommerce_store",
            ),
        )

    def update(
        self,
        store_id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._patch(
                _store_path(store_id),
                merge_attributes(attrs, kwargs),
                envelope="ecommerce_store",
            ),
        )


class AsyncEcommerceStores(AsyncBaseResource):
    async def list(self) -> AsyncList:
        return await self._list("/ecommerce/stores", "ecommerce_stores")

    async def find(self, store_id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._get(_store_path(store_id), envelope="ecommerce_store"),
        )

    async def create(
        self,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._post(
                "/ecommerce/stores",
                merge_attributes(attrs, kwargs),
                envelope="ecommerce_store",
            ),
        )

    async def update(
        self,
        store_id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._patch(
                _store_path(store_id),
                merge_attributes(attrs, kwargs),
                envelope="ecommerce_store",
            ),
        )


class EcommerceCustomers(BaseResource):
    def find(self, store_id: str | int, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._get(
                _store_record_path(store_id, "customers", id),
                envelope="ecommerce_customer",
            ),
        )

    def create(
        self,
        store_id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._post(
                _store_path(store_id, "customers"),
                merge_attributes(attrs, kwargs),
                envelope="ecommerce_customer",
            ),
        )

    def update(
        self,
        store_id: str | int,
        id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._patch(
                _store_record_path(store_id, "customers", id),
                merge_attributes(attrs, kwargs),
                envelope="ecommerce_customer",
            ),
        )


class AsyncEcommerceCustomers(AsyncBaseResource):
    async def find(self, store_id: str | int, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._get(
                _store_record_path(store_id, "customers", id),
                envelope="ecommerce_customer",
            ),
        )

    async def create(
        self,
        store_id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._post(
                _store_path(store_id, "customers"),
                merge_attributes(attrs, kwargs),
                envelope="ecommerce_customer",
            ),
        )

    async def update(
        self,
        store_id: str | int,
        id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._patch(
                _store_record_path(store_id, "customers", id),
                merge_attributes(attrs, kwargs),
                envelope="ecommerce_customer",
            ),
        )


class EcommerceOrders(BaseResource):
    def create(
        self,
        store_id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._post(
                _store_path(store_id, "orders"),
                merge_attributes(attrs, kwargs),
                envelope="ecommerce_order",
            ),
        )

    def update(
        self,
        store_id: str | int,
        id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._patch(
                _store_record_path(store_id, "orders", id),
                merge_attributes(attrs, kwargs),
                envelope="ecommerce_order",
            ),
        )


class AsyncEcommerceOrders(AsyncBaseResource):
    async def create(
        self,
        store_id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._post(
                _store_path(store_id, "orders"),
                merge_attributes(attrs, kwargs),
                envelope="ecommerce_order",
            ),
        )

    async def update(
        self,
        store_id: str | int,
        id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._patch(
                _store_record_path(store_id, "orders", id),
                merge_attributes(attrs, kwargs),
                envelope="ecommerce_order",
            ),
        )


class EcommerceProducts(BaseResource):
    def find(self, store_id: str | int, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._get(
                _store_record_path(store_id, "products", id),
                envelope="ecommerce_product",
            ),
        )

    def create(
        self,
        store_id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._post(
                _store_path(store_id, "products"),
                merge_attributes(attrs, kwargs),
                envelope="ecommerce_product",
            ),
        )

    def update(
        self,
        store_id: str | int,
        id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._patch(
                _store_record_path(store_id, "products", id),
                merge_attributes(attrs, kwargs),
                envelope="ecommerce_product",
            ),
        )


class AsyncEcommerceProducts(AsyncBaseResource):
    async def find(self, store_id: str | int, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._get(
                _store_record_path(store_id, "products", id),
                envelope="ecommerce_product",
            ),
        )

    async def create(
        self,
        store_id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._post(
                _store_path(store_id, "products"),
                merge_attributes(attrs, kwargs),
                envelope="ecommerce_product",
            ),
        )

    async def update(
        self,
        store_id: str | int,
        id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._patch(
                _store_record_path(store_id, "products", id),
                merge_attributes(attrs, kwargs),
                envelope="ecommerce_product",
            ),
        )


class EcommerceVariants(BaseResource):
    def find(
        self,
        store_id: str | int,
        product_id: str | int,
        id: str | int,
        /,
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._get(
                _product_variant_path(store_id, product_id, id),
                envelope="ecommerce_product_variant",
            ),
        )

    def create(
        self,
        store_id: str | int,
        product_id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._post(
                _product_variants_path(store_id, product_id),
                merge_attributes(attrs, kwargs),
                envelope="ecommerce_product_variant",
            ),
        )

    def update(
        self,
        store_id: str | int,
        product_id: str | int,
        id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._patch(
                _product_variant_path(store_id, product_id, id),
                merge_attributes(attrs, kwargs),
                envelope="ecommerce_product_variant",
            ),
        )


class AsyncEcommerceVariants(AsyncBaseResource):
    async def find(
        self,
        store_id: str | int,
        product_id: str | int,
        id: str | int,
        /,
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._get(
                _product_variant_path(store_id, product_id, id),
                envelope="ecommerce_product_variant",
            ),
        )

    async def create(
        self,
        store_id: str | int,
        product_id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._post(
                _product_variants_path(store_id, product_id),
                merge_attributes(attrs, kwargs),
                envelope="ecommerce_product_variant",
            ),
        )

    async def update(
        self,
        store_id: str | int,
        product_id: str | int,
        id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._patch(
                _product_variant_path(store_id, product_id, id),
                merge_attributes(attrs, kwargs),
                envelope="ecommerce_product_variant",
            ),
        )


class EcommerceCategories(BaseResource):
    def find(self, store_id: str | int, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._get(
                _store_record_path(store_id, "categories", id),
                envelope="ecommerce_category",
            ),
        )

    def create(
        self,
        store_id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._post(
                _store_path(store_id, "categories"),
                merge_attributes(attrs, kwargs),
                envelope="ecommerce_category",
            ),
        )

    def update(
        self,
        store_id: str | int,
        id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._patch(
                _store_record_path(store_id, "categories", id),
                merge_attributes(attrs, kwargs),
                envelope="ecommerce_category",
            ),
        )


class AsyncEcommerceCategories(AsyncBaseResource):
    async def find(self, store_id: str | int, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._get(
                _store_record_path(store_id, "categories", id),
                envelope="ecommerce_category",
            ),
        )

    async def create(
        self,
        store_id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._post(
                _store_path(store_id, "categories"),
                merge_attributes(attrs, kwargs),
                envelope="ecommerce_category",
            ),
        )

    async def update(
        self,
        store_id: str | int,
        id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._patch(
                _store_record_path(store_id, "categories", id),
                merge_attributes(attrs, kwargs),
                envelope="ecommerce_category",
            ),
        )


class EcommerceCarts(BaseResource):
    def create(
        self,
        store_id: str | int,
        customer_id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._post(
                _customer_cart_path(store_id, customer_id),
                merge_attributes(attrs, kwargs),
                envelope="ecommerce_cart",
            ),
        )

    def delete(self, store_id: str | int, customer_id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._delete(
                _customer_cart_path(store_id, customer_id),
                envelope="ecommerce_cart",
            ),
        )


class AsyncEcommerceCarts(AsyncBaseResource):
    async def create(
        self,
        store_id: str | int,
        customer_id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._post(
                _customer_cart_path(store_id, customer_id),
                merge_attributes(attrs, kwargs),
                envelope="ecommerce_cart",
            ),
        )

    async def delete(self, store_id: str | int, customer_id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._delete(
                _customer_cart_path(store_id, customer_id),
                envelope="ecommerce_cart",
            ),
        )


class Ecommerce:
    """Namespace of ecommerce resource readers."""

    def __init__(self, transport: Transport) -> None:
        self.stores = EcommerceStores(transport)
        self.customers = EcommerceCustomers(transport)
        self.orders = EcommerceOrders(transport)
        self.products = EcommerceProducts(transport)
        self.variants = EcommerceVariants(transport)
        self.categories = EcommerceCategories(transport)
        self.carts = EcommerceCarts(transport)

    def __repr__(self) -> str:
        return f"<{type(self).__name__}>"


class AsyncEcommerce:
    """Namespace of asynchronous ecommerce resource readers."""

    def __init__(self, transport: AsyncTransport) -> None:
        self.stores = AsyncEcommerceStores(transport)
        self.customers = AsyncEcommerceCustomers(transport)
        self.orders = AsyncEcommerceOrders(transport)
        self.products = AsyncEcommerceProducts(transport)
        self.variants = AsyncEcommerceVariants(transport)
        self.categories = AsyncEcommerceCategories(transport)
        self.carts = AsyncEcommerceCarts(transport)

    def __repr__(self) -> str:
        return f"<{type(self).__name__}>"
