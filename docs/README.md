# Documentation

This is the index of the documentation of the observability platform. It is for anyone who works on the
platform and needs to find a document.

- [architecture/overview.md](architecture/overview.md): goal, scope, constraints, the C4 diagrams and the domain core.
- [api/log-ingestion.md](api/log-ingestion.md): the gRPC API that receives logs, its limits and errors, and the message published to the broker.
- [use-cases/ingest-logs.md](use-cases/ingest-logs.md): how an application sends logs, with its error flows.
- [use-cases/persist-logs.md](use-cases/persist-logs.md): how the worker stores the logs, with its retries and dead-letter queue.
- [use-cases/delete-expired-data.md](use-cases/delete-expired-data.md): how the data that exceeded the retention is deleted every day, and how to schedule it.
- [adr/README.md](adr/README.md): architecture decisions and the exceptions to the guides.
- [adr/0000-template.md](adr/0000-template.md): template for new architecture decision records.
- [debt/README.md](debt/README.md): work postponed on purpose, technical and functional.
