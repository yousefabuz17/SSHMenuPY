import threading
from concurrent.futures import ThreadPoolExecutor
from time import perf_counter, sleep

from ..utils.common import force_exit, valid_int_value
from ..utils.warning import WarningSeverity


class TimeObject(WarningSeverity):
    """
    Encapsulates timed execution of an object or callable, providing monitoring,
    warning, and timeout capabilities.

    Attributes:
        WARN_AFTER (int): Seconds before starting warning messages.
        WARN_INTERVAL (int): Interval between warnings in seconds.
        TIMEOUT (int or None): Maximum allowed execution time before timeout.

    Initialization parameters:
        obj (callable or object): The callable or object to execute/monitor.
        *args: Positional arguments for the callable (if any).
        warn_after (int): Seconds before first warning message.
        timeout (int or None): Timeout in seconds for the execution.
        warn_interval (int): Interval in seconds between repeated warnings.
        **kwargs: Keyword arguments for the callable (if any).

    Behavior:
        - Warning messages are issued in a background thread starting after `warn_after` seconds,
          and repeated every `warn_interval` seconds, with progressively escalating severity.
        - If either `warn_after` or `warn_interval` is not set to a valid integer, warnings
          will be suppressed and the process will run silently.
        - If `timeout` is not set (None), the wrapped process will run indefinitely unless
          interrupted externally.
        - The total execution duration is tracked and available via the `duration` property.

    Usage:
        >>> def long_running_task():
        ...     # Some long-running code here
        ...     sleep(10)
        >>> timer = TimeObject(long_running_task, warn_after=2, timeout=5)
        >>> timer.start()  # Will raise TimeoutError after 5 seconds with warnings

    This class runs the wrapped callable in a separate thread with timeout support,
    emitting progressive warning messages via the WarningSeverity mechanism.
    """

    WARN_AFTER = 3
    WARN_INTERVAL = 5
    TIMEOUT = None

    __slots__ = (
        "_obj",
        "_warn_after",
        "_timeout",
        "_warn_interval",
        "_args",
        "_kwargs",
        "_recursion_enabled",
        "_duration",
    )

    def __init__(
        self,
        obj,
        *args,
        warn_after=WARN_AFTER,  # Seconds to start warning
        timeout=None,  # Seconds to timeout execution
        warn_interval=WARN_INTERVAL,  # Repeat warning every X seconds
        **kwargs,
    ):
        self._obj = obj
        self._warn_after = warn_after
        self._timeout = timeout
        self._warn_interval = warn_interval
        self._args = args
        self._kwargs = kwargs

        self._recursion_enabled = hasattr(self, "_recursion_enabled")

        self._duration = None

    def _verbose_warnings(self) -> bool:
        return any((self._warn_after, self._warn_interval))

    def _has_kwargs(self) -> bool:
        return any((self._args, self._kwargs))

    def _check_args(self) -> None:
        self._verbose_warnings = True

        if not any((self._warn_after, self._warn_interval)):
            self._verbose_warnings = False

        if not valid_int_value(self._warn_after):
            self._warn_after = self.WARN_AFTER

        if not valid_int_value(self._warn_interval):
            self._warn_interval = self.WARN_INTERVAL

        if not valid_int_value(self._timeout):
            self._timeout = self.TIMEOUT

    def _is_callable(self) -> bool:
        return callable(self._obj)

    def _initiate_obj(self):
        is_callable = self._is_callable()
        if is_callable and self._has_kwargs():
            return self._obj(*self._args, **self._kwargs)
        elif is_callable:
            return self._obj()
        else:
            return self._obj

    def _start_thread(self, target, start=True):
        _thread = threading.Thread(target=target, daemon=True)
        if start:
            _thread.start()
        else:
            return _thread

    def _send_warning(self, msg, color="yellow", stacklevel=1) -> None:
        self.warn(msg, color=color, stacklevel=stacklevel)

    def _calculate_duration(self, current_timer, end_time=None) -> float:
        if end_time is None:
            end_time = perf_counter()
        return end_time - current_timer

    def _update_duration(self, duration) -> None:
        self._duration = duration

    def _warning_msg(self, elapsed_time, category="info") -> str:
        et = "{:.3f}s elapsed".format(elapsed_time)
        messages = {
            "info": "[{}] Process is still currently running... [{}]",
            "recursion": (
                "[{}] Recursive parsing is still currently running... [{}]. "
                "You may want to disable recursion, increase the timeout (if applicable), "
                "or reduce the recursion depth if the delay is unexpected."
            ),
            "restart": "[{}] Consider restarting the process if the delay is unexpected. [{}]",
            "error": "[{}] Process has timed out after [{}].",
        }
        return messages.get(category, messages["info"]).format(category.upper(), et)

    def start(self) -> None:
        """
        Start the timed execution of the wrapped object or process, monitoring for timeouts
        and issuing progressively escalating warnings based on elapsed time.

        Raises:
            TimeoutError: If the execution time exceeds the specified timeout ().
            Exception: For any uncaught errors that occur during execution.
        """
        self._check_args()
        time_start = perf_counter()
        finished = threading.Event()
        elapsed = None

        def warning_loop():
            """Background thread to periodically emit warnings during long execution."""
            nonlocal elapsed
            sleep(self._warn_after)  # Initial delay before starting to warn
            elapsed = self._warn_after

            num_warnings = 0
            stack_level = 1
            category = "info"

            if self._verbose_warnings:
                while not finished.is_set():
                    # Construct and issue a warning
                    msg = self._warning_msg(elapsed, category=category)
                    self._send_warning(msg, stacklevel=stack_level)

                    sleep(self._warn_interval)
                    elapsed += self._warn_interval
                    num_warnings += 1

                    # Escalate warning severity and stack level as time progresses
                    if num_warnings == 2:
                        stack_level = 2
                    elif 3 <= num_warnings <= 4:
                        stack_level = 3
                        if num_warnings == 4:
                            category = "restart"
                        else:
                            category = "info"
                    elif 5 <= num_warnings < 9:
                        if num_warnings == 7:
                            category = "restart"
                        else:
                            category = "info"
                    elif num_warnings >= 10:
                        if num_warnings == 10 and self._recursion_enabled:
                            category = "recursion"
                        else:
                            category = "info"

        self._start_thread(target=warning_loop)

        # Use a thread pool to run the main task with timeout support
        with ThreadPoolExecutor(max_workers=1) as executor:
            try:
                future = executor.submit(self._initiate_obj)
                future.result(timeout=self._timeout)  # Block until done or timeout

                finished.set()  # Task completed — stop warning loop
            except TimeoutError:
                if self._timeout is None:
                    # If no timeout is set, use the current elapsed time
                    self._timeout = self._calculate_duration(elapsed)

                msg = self._warning_msg(self._timeout, category="error")
                self.raise_warning(msg, exception=TimeoutError)
            except KeyboardInterrupt:
                force_exit(1)

        duration = self._calculate_duration(time_start)
        self._update_duration(duration)

    @property
    def duration(self):
        """
        Get the total duration of the timed execution in seconds (float).
        """
        return self._duration
