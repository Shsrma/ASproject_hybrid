FROM maven:3.9-eclipse-temurin-25 AS builder

WORKDIR /app
COPY . .

# Build the application
RUN mvn clean package -DskipTests

# Runtime stage. eclipse-temurin does not publish a "-jre-slim" tag for
# Java 25 (that naming convention doesn't exist for this image) -
# confirmed against the real registry during Docker validation;
# "-jre-jammy" is the smallest Debian/Ubuntu-base variant actually
# published for this version.
FROM eclipse-temurin:25-jre-jammy

WORKDIR /app

# Copy the shaded ("uber") JAR specifically - `mvn package` always produces
# both a thin jar (java-microservice-<version>.jar, no bundled
# dependencies) and the shaded one (...-uber.jar, with Jackson etc. bundled
# per the maven-shade-plugin execution in pom.xml). A glob matching both
# is ambiguous for COPY with a single destination filename, and the thin
# jar alone would fail at startup with NoClassDefFoundError the moment any
# Jackson class is touched - this must resolve to exactly the uber jar.
COPY --from=builder /app/target/java-microservice-*-uber.jar app.jar

# Set environment variables
ENV JAVA_PORT=9000

# Expose port
EXPOSE 9000

# Health check. Neither wget nor curl is present in eclipse-temurin's
# *-jre-jammy runtime image (confirmed during Docker validation - the
# previous wget-based check failed every single interval with "wget: not
# found", leaving the container permanently reported unhealthy to
# anything watching its health status, e.g. docker-compose's
# `depends_on: condition: service_healthy`, even though the service
# itself was responding correctly). bash *is* present, so this performs
# a real HTTP GET via bash's /dev/tcp and checks for a 200 status line,
# without adding any new package to the runtime image.
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
  CMD bash -c 'exec 3<>/dev/tcp/127.0.0.1/9000 && printf "GET /health HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n" >&3 && head -n 1 <&3 | grep -q "200"' || exit 1

# Run application
ENTRYPOINT ["java", "-jar", "app.jar"]
