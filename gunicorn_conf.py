"""Start auxiliary jobs after the application is loaded in its only worker."""
def post_worker_init(worker):
    from app import start_background_workers
    start_background_workers()

# Do not trust proxy-supplied scheme or client IP headers. The local proxy terminates TLS.
forwarded_allow_ips = ""
