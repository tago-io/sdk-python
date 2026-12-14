**Utils**
============

=========
envToJson
=========

Converts **Environment Variables** from the analysis to an object.

    **Parameters:**

        | **environment**: list[dict[key: str, value: str]]
        | Array of environment items from TagoIO.

    **Returns:**

        | **result**: dict[key: str, value: str]
        | Object representing the converted environment array.

    .. code-block::
        :caption: **Example:**

            EXAMPLE_OF_ENVIRONMENT_VARIABLES_FROM_THE_ANALYSIS = [
                {"key": "temperature", "value": "25"},
                {"key": "temperature", "value": "60"},
                {"key": "humidity", "value": "27"},
            ]

            from tagoio_sdk.modules.Utils.envToJson import envToJson


            def my_analysis(context, scope: list):
                env = envToJson(context.environment)
                # env = {
                #   'temperature': '60',
                #   'humidity': '27',
                # }

    **Note:**

    This method will replace duplicate keys with the last one.

=================
parseAIGeneration
=================

Reads an AI generation job from a callback Analysis scope.

When a job started with ``callback`` reaches a final status, the API runs the callback Analysis with the job
as ``scope[0]``. If the API process running the job stops, the callback does not run.

    **Parameters:**

        | **value**: Any
        | Scope item to read, usually ``scope[0]``.

    **Returns:**

        | **result**: :ref:`AIGeneration` or None
        | The job with its dates parsed, or None when the value is not a generation job, for example when the
          Analysis also runs from other triggers.

    .. code-block::
        :caption: **Example:**

            from tagoio_sdk import Analysis
            from tagoio_sdk.modules.Utils.parseAIGeneration import parseAIGeneration


            def handle_report(context, scope: list):
                job = parseAIGeneration(scope[0]) if scope else None
                if job and job["status"] == "completed":
                    print(job["output"]["text"])


            Analysis.use(handle_report)
