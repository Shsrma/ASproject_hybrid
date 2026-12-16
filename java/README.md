# BlockShareCloud Java 25 Microservice (`java/`)

Lightweight HTTP microservice built on `com.sun.net.httpserver.HttpServer`, JDK 25, and Jackson `2.18.2`.

## Capabilities

- **`POST /verify`**: Independent block and chain SHA-256 verification using `PythonCanonicalJson` (`com.blocksharecloud.jsoncanon`), reproducing Python's `json.dumps(obj, sort_keys=True)` byte-for-byte.
- **`GET /health`**: Liveness check (`200 { "status": "healthy" }`).
- **`GET /timezone?region=<ZoneId>`**: Resolves `java.time.ZoneId` with URL decoding and safe fallback to `"UTC"`.
- **`GET /translate?text=...&lang=...`**: Placeholder JSON echo service with URL decoding and Jackson JSON escaping.

## Build, Test, and Run

```powershell
cd java
mvn clean test package
java -jar target\java-microservice-1.0.0-uber.jar
```

> Always execute `java-microservice-1.0.0-uber.jar` (not the thin `java-microservice-1.0.0.jar`), because the shaded uber JAR bundles `jackson-databind`. Set `JAVA_PORT` (default `9000`) to customize the listening port.
