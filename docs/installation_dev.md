## Installation for development

### Requirements

 * nodejs (+ npm)
 * python 3.x and [uv](https://docs.astral.sh/uv/getting-started/installation/)
 * libpq (only if postgres should be used)
 * sqlite3 [with JSON1 enabled](https://code.djangoproject.com/wiki/JSON1Extension)
 * redis (in production, not needed for development)

### Installation

Install [uv](https://docs.astral.sh/uv/getting-started/installation/), then:

    git clone https://github.com/liqd/adhocracy-plus.git
    cd adhocracy-plus
    make install
    make fixtures

### Start virtual environment

    source .venv/bin/activate

### Check if tests work

    make test

### Start a local server

    make watch

### Use postgresql database for testing

run the following command once:
```
make postgres-create
```
to start the test server with postgresql, run:
```
export DATABASE=postgresql
make postgres-start
make watch
```

Go to http://localhost:8004/ and login with admin@liqd.net | password

### Run several dev servers in parallel

Browsers do not scope cookies by port, so two servers on `localhost` would
overwrite each other's `sessionid` cookie and log you out of one of them when
you log into the other. The dev settings derive the session cookie name from
the port the server is started on (`sessionid_8004`, `sessionid_8005`, ...), so
use a different port per server:

    make server 8005
    make watch 8005
    make run 127.0.0.1:8005

Changing the port changes the cookie name, so you have to log in again once.

### Use Celery for task queues

For a celery worker to pick up tasks you need to make sure that:
- the redis server is running
- the celery config parameter "always eager" is disabled (add `CELERY_TASK_ALWAYS_EAGER = False` to your `local.py`)

To start a celery worker node in the foreground, call:
```
make celery-worker-start
```

To inspect all registered tasks, list the running worker nodes, call:
```
make celery-worker-status
```

To send a dummy task to the queue and report the result, call:
```
make celery-worker-dummy-task
```

## Installation on a production system

You like adhocracy+ and want to run your own version? An installation guide for production systems can be found [here](./installation_prod.md).

## Contributing or maintaining your own fork

If you found an issue, want to contribute, or would like to add your own features to your own version of adhocracy+, check out [contributing](./contributing.md).

## Security

We care about security. So, if you find any issues concerning security, please send us an email at info [at] liqd [dot] net.
