**AI**
======

Generate responses with the profile's AI from an Analysis. Pure completion: no chat history and no TagoIO tools.

All methods require an Analysis token with the **AI** / **Access** policy in Access Management.

========
generate
========

Generates a response with the profile's AI.

The API waits up to ``wait`` seconds (default 10, max 25). If the generation finishes in time, the returned job has
a final status (``completed``, ``incomplete`` or ``failed``). Otherwise it is still ``queued`` or ``in_progress``.
Use `generateAndWait`_ to wait for the finished job, or set ``callback`` to run an Analysis when it finishes.

Raises ``TagoIORequestError`` with the API's message when the profile already runs 3 generations or used up its
free monthly AI requests (429), when the AI Wallet has no funds (402), or when the body is invalid (400).

The SDK sends the request again only when it could not connect to the API. After any other failure, such as a
timeout, call again with the same ``idempotencyKey``: the API returns the existing job instead of starting a second
generation.

    **Parameters:**

        | **params**: :ref:`AIGenerateParams`
        | Messages, model options, and how long to wait.

        | *Optional* **options**: :ref:`AIGenerateOptions`
        | Idempotency key for the request.

    **Returns:**

        | :ref:`AIGeneration`

    .. code-block:: python

        # If receive an error "Authorization Denied", check policy "AI" / "Access" for the Analysis in Access Management.
        from tagoio_sdk import Resources

        # Let another Analysis handle the result, with the job as its scope
        resources = Resources()
        resources.ai.generate({
            "messages": "Write the weekly report for these readings: ...",
            "wait": 0,
            "callback": {"analysis": "report-handler-analysis-id"},
        })


===============
generateAndWait
===============

Generates a response and waits up to ``timeout`` seconds (default 25) for the generation to finish.
This method sets ``wait`` itself, so a ``wait`` in ``params`` is ignored.

Returns the job once its status is ``completed``, ``incomplete`` or ``failed``. If it is still ``queued`` or
``in_progress`` at the timeout, returns the job as last read: the generation keeps running on the API, and
`getGeneration`_ reads it later by ``job["id"]``.

Each request is limited to the time left plus a few seconds. Requests that get no response or a 5xx are retried only
while time remains, always with the same idempotency key, so a retry never starts a second generation. If they still
fail at the timeout, the call raises ``TagoIORequestError`` only when no job was started. API rejections (4xx) are
not retried; see `generate`_. For generations that may take longer than the Analysis can run, use `generate`_
with ``callback``.

Raises ``ValueError`` when ``timeout`` is negative or not finite.

    **Parameters:**

        | **params**: :ref:`AIGenerateParams`
        | Messages and model options.

        | *Optional* **options**: :ref:`AIGenerateAndWaitOptions`
        | Timeout and idempotency key.

    **Returns:**

        | :ref:`AIGeneration`

    .. code-block:: python

        # If receive an error "Authorization Denied", check policy "AI" / "Access" for the Analysis in Access Management.
        from tagoio_sdk import Resources

        resources = Resources()
        job = resources.ai.generateAndWait({
            "system": "You summarize sensor readings in one sentence.",
            "messages": "Readings from the last hour: 21.5C, 22.1C, 23.8C",
        })
        if job["status"] in ("queued", "in_progress"):
            print(f"Still running, check later: {job['id']}")
        else:
            print(job["status"], job.get("output", {}).get("text"))

    .. code-block:: python
        :caption: **Structured output:**

        from tagoio_sdk import Resources

        resources = Resources()
        job = resources.ai.generateAndWait({
            "messages": "Classify: pump vibration at 12 mm/s",
            "response_format": {
                "type": "json_schema",
                "name": "alert",
                "schema": {
                    "type": "object",
                    "properties": {"severity": {"type": "string", "enum": ["low", "high"]}},
                    "required": ["severity"],
                },
            },
        })
        # `json` is None when the model did not return JSON. The API does not
        # check it against the schema, so validate it before use.
        result = job.get("output", {}).get("json") or {}
        if result.get("severity") in ("low", "high"):
            print(result["severity"])


=============
getGeneration
=============

Gets a generation job started by `generate`_, as it stands. The API answers right away; it does not wait for the
job to finish. Jobs are kept for 1 hour; a missing, expired, or other profile's job is rejected (404).

    **Parameters:**

        | **generationID**: :ref:`GenericID`
        | Job ID returned by ``generate`` or ``generateAndWait``.

    **Returns:**

        | :ref:`AIGeneration`

    .. code-block:: python

        # If receive an error "Authorization Denied", check policy "AI" / "Access" for the Analysis in Access Management.
        from tagoio_sdk import Resources

        resources = Resources()
        job = resources.ai.getGeneration("generation-id")
        print(job["status"], job.get("output", {}).get("text"))


.. toctree::

    AI_Type
