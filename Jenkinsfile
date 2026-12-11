// Jenkins declarative pipeline for the Multi-API Environment Status Dashboard.
// Triggered on every push to GitHub (GitHub webhook -> /github-webhook/),
// with SCM polling as a fallback when the webhook cannot reach Jenkins.
//JENKINSFILES
pipeline {
    agent any

    triggers {
        githubPush()
        pollSCM('H/5 * * * *')
    }

    options {
        timestamps()
        timeout(time: 15, unit: 'MINUTES')
        buildDiscarder(logRotator(numToKeepStr: '20'))
    }

    environment {
        VENV = "${WORKSPACE}/.venv"
    }

    stages {
        stage('Checkout') {
            steps {
                checkout scm
                sh 'git log -1 --pretty=format:"%h %an: %s"'
            }
        }

        stage('Set up Python') {
            steps {
                sh '''
                    python3 -m venv "$VENV"
                    . "$VENV/bin/activate"
                    pip install --upgrade pip
                    pip install -r requirements-dev.txt
                '''
            }
        }

        stage('Lint') {
            steps {
                sh '. "$VENV/bin/activate" && flake8 site_dashboard tests'
            }
        }

        stage('Unit Tests') {
            steps {
                sh '''
                    . "$VENV/bin/activate"
                    coverage run -m unittest discover -s tests -t . -v
                    coverage report -m --fail-under=85
                    coverage xml -o coverage.xml
                '''
            }
        }

        stage('Smoke Test') {
            // Starts the web dashboard and checks the /health endpoint.
            steps {
                sh '''
                    . "$VENV/bin/activate"
                    python -m site_dashboard --web --port 5050 &
                    APP_PID=$!
                    sleep 3
                    curl -fsS http://127.0.0.1:5050/health
                    kill $APP_PID
                '''
            }
        }

        stage('Package') {
            // GIT_BRANCH is 'origin/main' in a normal Pipeline job; BRANCH_NAME is 'main' in multibranch.
            when { expression { (env.GIT_BRANCH ?: env.BRANCH_NAME ?: '').endsWith('main') } }
            steps {
                sh 'tar --exclude=.venv --exclude=.git -czf site-dashboard-${BUILD_NUMBER}.tar.gz site_dashboard requirements.txt README.md'
                archiveArtifacts artifacts: 'site-dashboard-*.tar.gz, coverage.xml', fingerprint: true
            }
        }
    }

    post {
        success { echo "Build #${BUILD_NUMBER} passed: all tests green." }
        failure { echo "Build #${BUILD_NUMBER} FAILED: check the stage logs above." }
        always  { cleanWs(deleteDirs: true, notFailBuild: true) }
    }
}
