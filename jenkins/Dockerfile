# Local Jenkins server for the CI/CD demo: official LTS image + Python 3.
# Build:  docker build -t devasc-jenkins jenkins
# Run:    docker run -d --name jenkins -p 8080:8080 -v jenkins_home:/var/jenkins_home devasc-jenkins
FROM jenkins/jenkins:lts
USER root
RUN apt-get update \
 && apt-get install -y --no-install-recommends python3 python3-venv python3-pip curl \
 && rm -rf /var/lib/apt/lists/*
USER jenkins
