FROM maven:3.9-eclipse-temurin-11 AS builder

WORKDIR /app
COPY java/ .

# Build the application
RUN mvn clean package -DskipTests

# Runtime stage
FROM eclipse-temurin:11-jre-slim

WORKDIR /app

# Copy JAR from builder
COPY --from=builder /app/target/java-microservice-*.jar app.jar

# Set environment variables
ENV JAVA_PORT=9000

# Expose port
EXPOSE 9000

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
  CMD wget --quiet --tries=1 --spider http://localhost:9000/health || exit 1

# Run application
ENTRYPOINT ["java", "-jar", "app.jar"]
