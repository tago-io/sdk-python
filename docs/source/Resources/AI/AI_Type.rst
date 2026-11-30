**AI Type**
===========


.. _AIGenerateMessage:

AIGenerateMessage
-----------------

    A conversation turn, in the same shape the AI chat uses: an :ref:`AIGenerateUserMessage` or
    an :ref:`AIGenerateAssistantMessage`.


.. _AIGenerateUserMessage:

AIGenerateUserMessage
---------------------

    **Attributes:**

        | **type**: "user"

        | **message**: str
        | Message text

        | *Optional* **files**: list[str]
        | Up to 5 TagoIO Files URLs from this profile, each up to 5 MB: images (``.png``, ``.jpg``, ``.jpeg``,
          ``.gif``, ``.webp``) or text (``.txt``, ``.csv``, cut at 100 KB). A request attaches at most 5 files across
          all its messages, counting a file each time it appears. The Analysis needs a **File** / **Access** policy
          for each file, unless the file is public


.. _AIGenerateAssistantMessage:

AIGenerateAssistantMessage
--------------------------

    **Attributes:**

        | **type**: "assistant"

        | **message**: str
        | Message text


.. _AIGenerateParams:

AIGenerateParams
----------------

    Body for an AI generation.

    **Attributes:**

        | **messages**: list[:ref:`AIGenerateMessage`] or str
        | Conversation so far. The last message must be a ``user`` message. A string is sent as a single user
          message. Messages and ``system`` together are limited to about 16,000 tokens

        | *Optional* **system**: str
        | System instructions for the model

        | *Optional* **model**: str
        | Catalog model to run. When omitted, the profile's chat model is used, then the free default model

        | *Optional* **effort**: "auto", "none", "low", "medium", "high", "xhigh" or "max"
        | Thinking effort. When omitted, the API resolves it for the model. A model that does not support the
          level rejects the request

        | *Optional* **custom**: bool
        | Marks ``model`` as a custom wire id for the profile's own provider key, not a catalog slug

        | *Optional* **response_format**: :ref:`AIGenerateResponseFormat`
        | Ask for JSON output that follows a JSON schema. The parsed object is returned in ``output.json``

        | *Optional* **max_output_tokens**: int
        | Maximum output tokens, a positive integer up to 18,000. When omitted, the AI chat default applies

        | *Optional* **image_detail**: "low", "high", "original" or "auto"
        | Detail level for every image attached to the request. Defaults to "high". Only OpenAI-family models
          read it; other providers ignore it

        | *Optional* **wait**: float
        | Seconds to wait for the result before the API answers with a pending job. Defaults to 10; values above
          25 wait 25. Must not be negative. Use 0 to return right away

        | *Optional* **callback**: dict[analysis: :ref:`GenericID`]
        | Analysis to run when the job reaches a final status, with the job as ``scope[0]``. The Analysis token
          must hold ``run_analysis`` on it, or the request is rejected before the job starts. If the API process
          running the job stops (for example, during a deploy), the job reads as ``failed`` with ``interrupted``
          and the callback does not run. Keep a fallback, such as reading the job with ``getGeneration``, when
          the result matters


.. _AIGenerateResponseFormat:

AIGenerateResponseFormat
------------------------

    **Attributes:**

        | **type**: "json_schema"

        | **name**: str
        | Letters, digits, ``_`` and ``-``, up to 64 characters

        | **schema**: dict
        | JSON schema for the output, up to 32 KB. The API does not check the output against it, so validate
          the output before use


.. _AIGenerateOptions:

AIGenerateOptions
-----------------

    **Attributes:**

        | *Optional* **idempotencyKey**: str
        | Key that makes the request safe to retry: a repeated key returns the existing job instead of starting
          a new one, even if the body differs. Letters, digits, ``_`` and ``-``, up to 64 characters. Kept for
          1 hour. When omitted, the SDK generates one per call so its own retries never start a second generation


.. _AIGenerateAndWaitOptions:

AIGenerateAndWaitOptions
------------------------

    **Attributes:**

        | *Optional* **idempotencyKey**: str
        | Same as in :ref:`AIGenerateOptions`

        | *Optional* **timeout**: float
        | Seconds to wait for the generation to finish. At the timeout, the job is returned as it is, possibly
          still ``queued`` or ``in_progress``. Defaults to 25, which leaves room inside the default 30 s Analysis
          timeout. 0 checks once without waiting. Must be finite


.. _AIGeneration:

AIGeneration
------------

    A generation job.

    **Attributes:**

        | **id**: :ref:`GenericID`
        | Job ID, for ``getGeneration``

        | **status**: "queued", "in_progress", "completed", "incomplete" or "failed"
        | ``queued`` or ``in_progress`` while running; ``completed``, ``incomplete`` or ``failed`` once finished

        | **created_at**: datetime

        | *Optional* **completed_at**: datetime
        | Set when the job finishes. Absent while it runs and on jobs that read as ``interrupted``

        | **model**: :ref:`AIGenerationModel` or None
        | Present from the start. None only when the model could not be resolved (``model_unavailable``)

        | *Optional* **output**: :ref:`AIGenerationOutput`
        | The generated response

        | *Optional* **incomplete_details**: dict[reason: "max_output_tokens" or "content_filter"]
        | Why an ``incomplete`` job stopped

        | *Optional* **error**: dict[code: str, message: str]
        | Why a ``failed`` job failed. ``code`` is "provider_error", "model_unavailable", "interrupted" or "timeout"

        | **billing**: :ref:`AIGenerationBilling`
        | How the generation is billed. Token counts are never returned

        | *Optional* **callback**: dict[analysis: :ref:`GenericID`, status: "pending", "sent" or "failed"]
        | The callback requested with the job. Inside the callback Analysis it still reads ``pending``: the API
          records ``sent`` or ``failed`` after the run


.. _AIGenerationModel:

AIGenerationModel
-----------------

    The model a generation runs on.

    **Attributes:**

        | **slug**: str
        | Catalog slug, or ``custom:<id>`` for a custom model on the profile's own provider key

        | **effort**: str
        | Resolved thinking effort


.. _AIGenerationOutput:

AIGenerationOutput
------------------

    **Attributes:**

        | **text**: str
        | Generated text

        | *Optional* **json**: Any
        | Present on ``completed`` jobs that gave ``response_format``: the parsed object, or None when the model
          did not return valid JSON. Neither the API nor the SDK checks it against the schema

        | **messages**: list[:ref:`AIGenerateAssistantMessage`]
        | Assistant turns, ready to append to your ``messages`` history


.. _AIGenerationBilling:

AIGenerationBilling
-------------------

    **Attributes:**

        | **mode**: "free", "wallet" or "byok"

        | *Optional* **charged**: str
        | Amount charged, as a decimal string, on a finished wallet job that was charged

        | *Optional* **currency**: str
        | Currency of ``charged``
