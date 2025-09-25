# OpenShift Distributed Tracing with OpenTelemetry Session hands on

## Use cases 

* Adding filtering of sensitive data
* Adding routing capabilities
* Simple traces to OpenTelemetryCollector(otc) container logs
* Simple traces to Tempo (Tempo Stack setup not included)
* Simple traces to Dynatrace (Dynatrace account/evaluation required)
* Simple traces to Sentry (Sentry account/evaluation required)
* Simple traces to Kafka
* Queuing signals during an outage (Kafka example)
* Filtering specific endpoints 
* probabilistic_sampler to avoid cost explosion
* tail_sampling alternative to filter and probabilistic_sampler

### Starting the OpenTelemetryCollector pod

* ensure to set the environment variables for the various external resources

    ```
    export SENTRY_DSN="" # your sentry DSN string
    export DYNATRACE_TENANT="" # the tenant part of the injection URI https://<tenant>.live.dynatrace.com
    export DYNATRACE_TOKEN="" # the token for your tenant
    export TEMPO_TENANT="" # the tenant id for your Tempo Stack
    ```
* add any required Custom CA Certs or trust bundle into the file `ca-bundle.crt` 

* generate a token with write permission for your Tempo Gateway injection

    ```
    oc create token <serviceAccountName> > token
    ```

* start the otc pod by executing following command

    ```
    podman run --rm -d --name=otc --replace --net=host \
     -e SENTRY_DSN="${SENTRY_DSN}" \
     -e DYNATRACE_TENANT="${DYNATRACE_TENANT}" \
     -e DYNATRACE_TOKEN="${DYNATRACE_TOKEN}" \
     -e TEMPO_TENANT=${TEMPO_TENANT} \
     -v otelqueue:/queues \
     -v $(pwd)/otc.yml:/config.yaml \
     -v $(pwd)/token:/var/run/secrets/token \
     -v $(pwd)/ca-bundle.crt:/etc/pki/tls/certs/ca-bundle.crt \
     docker.io/otel/opentelemetry-collector-contrib:latest \
     --config=/config.yaml
    ```

### Starting the Kafka broker pod

* start the kafka broker by executing following command

    ```
    podman run --net=host --replace --name broker -d --rm \
     -v $(pwd)/server.properties:/etc/kafka/docker/server.properties \
     docker.io/apache/kafka
    ```

### Start your opentelemetry client container

#### Build the image locally 

* execute following command to build the opentelemetry client container

    ```
    podman build -f Dockerfile -t osat:cli
    ```

#### Start the client container

* execute the following command to start a shell in the client container

    ```
    podman run --rm --net=host -ti \
     -e OTEL_EXPORTER_OTLP_ENDPOINT=http://127.0.0.1:4318 \
     -v $(pwd)/ca-bundle.crt:/etc/pki/tls/certs/ca-bundle.crt \
     -v $(pwd)/ca-bundle.crt:/usr/lib/python3.13/site-packages/certifi/cacert.pem \
     localhost/osat:cli
    ```

### Use cases walkthrough

#### Adding filtering of sensitive data

Filterin configuration has been included into the otc configuration.

* Execute following command in your client container to generate three simple traces

    ```
    python3 app.py 
    ```

* on the CLI output you will see the trace output which reads like

    ```
        "attributes": {
        "hello": "world",
        "something": "else",
        "process.command_line": "password=very-secret",
        "x-tenant": "ALL"
    },
    ```

* Execute following command in a new shell to check the otc container logs

    ``` 
    podman logs -f otc 
    ```

* in the otc logs the same spans shall read following 

    ```
    Attributes:
     -> hello: Str(world)
     -> something: Str(else)
     -> process.command_line: Str(password=***)
     -> x-tenant: Str(ALL)
    ```

* sensitive data (eq. password shall be redacted)

#### Adding routing capabilities

Routing configuration has been included into the otc configuration. Typically you will not switch routing based upon environment variables as show-cased and to simplify it was implemented for the session as follows.

* execute following command to send traces to Dynatrace (valid configuration of Dynatrace required)

    ```
    TENANT=dynatrace python3 app.py
    ```

* execute following command to send traces to Sentry (valid configuration of Sentry required)

    ```
    TENANT=sentry python3 app.py
    ```

* execute following command to send traces to Kafka

    ```
    TENANT=kafka python3 app.py
    ```

* Routing desicion in otc has been configure on the attribute *x-tenant* which is set with the *TENANT* environment accordingly

#### Simple traces to debug/tempo

* sending to otc debug/tempo which is the default without setting anything

* ensure to adjust the `otc.yml` configuration to point to your Tempo GRPC endpoint 

    ```
    otlp/ocp-collector:
      endpoint: https://otc.apps.example.com:443
      tls:
        ca_file: /etc/pki/tls/certs/ca-bundle.crt
    ```

* otlp addresses GRPC application/protobuf where otlphttp addresses the Tempo API through http application/protobuf content.

* ensure to adjust the `traces/local` exporters list in the `service/pipeline` accordingly if you switch the protocol transport

* restart the otc container to pickup your configuration changes

* connect to your opentelemetry client container and execute following command to generate three simple traces

    ```
    python3 app.py
    ```

* check your Tempo Frontend (Grafana/Cluster Observability Tracing Plugin for the Openshift UI)

* the traceid used will always be printed at the end of the client console output

#### Simple traces to dynatrace (valid configuration of Dynatrace required)

* connect to your opentelemetry client container and execute following command to generate three simple traces

    ```
    TENANT=dynatrace python3 app.py
    ```

* check your Dynatrace Console (be aware that it might take some time to show the trace depending on your account)

#### Simple traces to sentry (valid configuration of sentry required)

* connect to your opentelemetry client container and execute following command to generate three simple traces

    ```
    TENANT=sentry python3 app.py
    ```

* check your Sentry Console (be aware that it might take some time to show the trace depending on your account)

#### Simple traces to kafka

* connect to your opentelemetry client container and execute following command to generate three simple traces

    ```
    TENANT=kafka python3 app.py
    ```

* execute following command in your opentelemetry client container to consume the topic from the broker

    ```
    python3 consume-kafka.py
    ```

* output of the script should look like 

    ```
    ConsumerRecord(topic='otlp_traces', partition=0, leader_epoch=0, offset=6, timestamp=1758799566583, timestamp_type=0, ...
    ```

#### Queuing signals during an outage (Kafka example)

* stop the kafka broker container by executing following command

    ```
    podman rm -f broker
    ```

* connect to your opentelemetry client container and execute following command to generate multiple simple traces

    ```
    for x in $(seq 1 10) ; do python3 app.py ; done
    ```

* execute following command in your opentelemetry client container to verify that no messages are consumeable 

    ```
    python3 consume-kafka.py c
    ```

* restart the Kafka broker by executing following command

    ```
    podman run --net=host --replace --name broker -d --rm \
     -v $(pwd)/server.properties:/etc/kafka/docker/server.properties \
     docker.io/apache/kafka
    ```

* execute following command in your opentelemetry client container to verify messages have been dequeued from otc 

    ```
    # NOTE it might take some time to dequeue the messages to the broker
    # retry the command multiple times until it reads `found 10 records in topic`
    python3 consume-kafka.py c
    ```

#### Filtering specific endpoints

* enable the `filter/health` in the `traces/local` pipeline 
* execute following command in your opentelemetry client container 

    ```
    FILTER=1 python3 app.py
    ```

* addin the `FILTER=1` environment Flag will add the attribute the filter matches to the traces generated

#### probabilistic_sampler to avoid cost explosion

* enable the `probabilistic_sampler/traces` processor in the `traces/local` pipeline 

#### tail_sampling alternative to filter and probabilistic_sampler

* enable the `tail_sampling` processor in all service/pipelines by uncomment it in the generic `traces` pipeline accordingly.
