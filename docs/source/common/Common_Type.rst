
.. _GenericID:

GenericID
---------

    | **GenericID**: str
    | ID used on TagoIO, string with 24 character

.. _Base64:

Base64
------

    | **Base64**: str

.. _GenericToken:

GenericToken
------------

    | **GenericToken**: str
    | Token used on TagoIO, string with 36 characters

.. _ExpireTimeOption:

ExpireTimeOption
----------------

    | **ExpireTimeOption**: "never" or datetime

.. _PermissionOption:

PermissionOption
----------------

    | **PermissionOption**: Literal["write", "read", "full", "deny"]

.. _Conditionals:

Conditionals
------------

    | **Conditionals**: Literal["<", ">", "=", "!", "><", "*"]

.. _RunTypeOptions:

RunTypeOptions
----------------

    | **RunTypeOptions**: Literal["node-legacy", "python-legacy", "node-rt2025", "python-rt2025", "deno-rt2025"]

.. _TokenCreateResponse:

TokenCreateResponse
-------------------

    **Attributes:**

        | **token**: GenericToken
        | **expire_date**: :ref:`ExpireTimeOption`
        | **permission**: :ref:`PermissionOption`

.. _ProfileTokenDataList:

ProfileTokenDataList
--------------------

    A Profile Token as listed. Only the requested fields are present, and older servers never send "id".

    **Attributes:**

        | **id**: :ref:`GenericID`
        | **name**: str
        | **permission**: :ref:`PermissionOption`
        | **origin**: str (not available as a list field)
        | **expire_time**: :ref:`ExpireTimeOption`
        | **created_at**: datetime
        | **created_by**: Optional[str]
        | **last_used_at**: Optional[datetime]
        | **token**: :ref:`GenericToken` (older servers only; newer servers answer "id" instead)

.. _ProfileTokenListQuery:

ProfileTokenListQuery
---------------------

    **Attributes:**

        | **page**: int
        | **amount**: int
        | **fields**: list of "id", "name", "token", "permission", "expire_time", "created_at", "created_by", "last_used_at"
        | **filter**: dict with "name", "permission" or "token" (the whole token value)
        | **orderBy**: ["name", "permission" or "created_at", "asc" or "desc"]

.. _ProfileTokenCreateResponse:

ProfileTokenCreateResponse
--------------------------

    A Profile Token as created. Store "token": newer servers never show the value again.

    **Attributes:**

        | **token**: :ref:`GenericToken`
        | **id**: :ref:`GenericID` (absent from older servers and from sign-in tokens)
        | **name**: str
        | **profile**: :ref:`GenericID`
        | **permission**: :ref:`PermissionOption`
        | **origin**: str
        | **created_by**: Optional[str]
        | **renew_count**: int
        | **last_used_at**: Optional[datetime] (present wherever "id" is)
        | **expire_time**: datetime (absent when the token never expires)

.. _TagsObj:

TagsObj
-------

    **Attributes:**

        | **key**: str
        | **value**: str

.. _File:

File
----

    **Attributes:**

        | **url**: str
        | **md5**: str
        | **path**: str

.. _FixedPositionValue:

FixedPositionValue
------------------

    **Attributes:**

        | **color**: str
        | **icon**: str
        | **value**: str
        | **x**: str
        | **y**: str

.. _SentValue:

SentValue
---------

    **Attributes:**

        | **label**: str
        | **value**: Union[str, int, float, bool]

.. _Metadata:

Metadata
--------

    **Attributes:**

        | **color**: Optional[str]
        | **x**: Optional[Union[str, int, float]]
        | **y**: Optional[Union[str, int, float]]
        | **label**: Optional[str]
        | **file**: Optional[:ref:`File`]
        | **icon**: Optional[str]
        | **fixed_position**: Optional[dict[str, :ref:`FixedPositionValue`]]
        | **sentValues**: Optional[list[:ref:`SentValue`]]
        | **old_value**: Optional[Union[str, int, float, bool]]

.. _CommonLocationGeoJSON:

LocationGeoJSON
---------------

    **Attributes:**

        | **type**: Literal["Point"]
        | **coordinates**: list[Union[Longitude, Latitude]]

.. _LocationLatLng:

LocationLatLng
--------------

    **Attributes:**

        | **lat**: float
        | **lng**: float

.. _CommonData:

Data
----

    **Attributes:**

        | **id**: str
        | **device**: str
        | **variable**: str
        | **value**: Union[str, float, int, bool]
        | **group**: str
        | **unit**: str
        | **time**: Optional[Union[str, datetime]]
        | **location**: Optional[Union[:ref:`CommonLocationGeoJSON`, :ref:`LocationLatLng`, None]]

.. _TokenDataList:

TokenDataList
-------------

    **Attributes:**

        | **token**: GenericToken
        | **name**: str
        | **type**: str
        | **permission**: PermissionOption
        | **serie_number**: Optional[str]
        | **last_authorization**: Optional[datetime]
        | **verification_code**: Optional[str]
        | **expire_time**: ExpireTimeOption
        | **ref_id**: str
        | **created_at**: datetime
        | **created_by**: Optional[str]

.. _CommonTokenData:

TokenData
---------

    **Attributes:**

        | **name**: str
        | **expire_time**: Optional[:ref:`ExpireTimeOption`]
        | **permission**: :ref:`PermissionOption`
        | **serie_number**: Optional[str]
        | **verification_code**: Optional[str]
        | **middleware**: Optional[str]

.. _Query:

Query
-----------------
    **Attributes:**

        | **page**: Optional[int]
        | **amount**: Optional[int]
        | **fields**: Optional[list[str]]
        | **filter**: Optional[any]
        | **orderBy**: Optional[list["asc" or "desc"]]

    .. code-block::
        :caption: **Example:**

            orderBy = {
                "page": 1,
                "fields": ["id", "name"],
                "filter": {"name": "test"},
                "amount": 20,
                "orderBy": ["name", "asc"]
            }
