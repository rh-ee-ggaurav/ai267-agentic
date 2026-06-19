# Stage 1: Extract the official 'oc' binary
FROM registry.redhat.io/openshift4/ose-cli:latest AS cli-builder

# Stage 2: Build the final Python MCP container
FROM registry.access.redhat.com/ubi9/python-311:latest

# Switch to root ONLY to copy the binary and set executable permissions
USER root
COPY --from=cli-builder /usr/bin/oc /usr/local/bin/oc
RUN chmod 755 /usr/local/bin/oc

# Switch back to the standard Red Hat application user BEFORE installing Python modules
USER 1001

# MUST be /opt/app-root/src so pip installs into the correct pre-configured Python path
WORKDIR /opt/app-root/src

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY mcp_server.py .

CMD ["python", "mcp_server.py"]
