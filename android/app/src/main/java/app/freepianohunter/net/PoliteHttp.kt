package app.freepianohunter.net

import okhttp3.OkHttpClient
import okhttp3.Request
import java.util.concurrent.TimeUnit

class SourceException(message: String) : Exception(message)
class BlockedException(message: String) : Exception(message)

data class HttpResponse(
    val status: Int,
    val url: String,
    val body: String,
    val bytes: ByteArray = ByteArray(0),
    val contentType: String = "",
)

class PoliteHttp(
    private val rateLimitMs: Long = 1150L,
) {
    private val client = OkHttpClient.Builder()
        .followRedirects(true)
        .connectTimeout(25, TimeUnit.SECONDS)
        .readTimeout(25, TimeUnit.SECONDS)
        .build()
    private var last = 0L
    val blocked = mutableSetOf<String>()

    @Synchronized
    fun get(source: String, url: String, headers: Map<String, String> = emptyMap(), binary: Boolean = false): HttpResponse {
        if (source in blocked) {
            throw BlockedException("$source skipped after persistent access denial or rate limiting")
        }
        val attempts = if (source == "craigslist") 2 else 1
        var error = "unknown error"
        repeat(attempts) { attempt ->
            waitTurn()
            val builder = Request.Builder()
                .url(url)
                .header("User-Agent", "FreePianoHunter/1.0.0 (Android; +https://github.com/mjmichaelware/free-piano-hunter)")
                .header("Accept", "*/*")
            headers.forEach { (k, v) -> builder.header(k, v) }
            try {
                client.newCall(builder.build()).execute().use { response ->
                    last = System.currentTimeMillis()
                    val bytes = response.body?.bytes() ?: ByteArray(0)
                    if (bytes.size > 10_000_000) {
                        throw SourceException("Response larger than 10 MB: $url")
                    }
                    val body = if (binary) "" else bytes.toString(Charsets.UTF_8)
                    val result = HttpResponse(
                        status = response.code,
                        url = response.request.url.toString(),
                        body = body,
                        bytes = bytes,
                        contentType = response.header("Content-Type") ?: "",
                    )
                    if (result.status in 200..299) return result
                    if (result.status in listOf(404, 410) && !binary) return result
                    error = "HTTP ${result.status} for $url"
                    if (result.status == 429) {
                        blocked.add(source)
                        throw BlockedException("$error; source stopped due to rate limiting")
                    }
                    if (result.status == 403) {
                        if (attempt + 1 == attempts) {
                            blocked.add(source)
                            throw BlockedException("$error; source stopped")
                        }
                    } else if (result.status in 400..499 && result.status != 408) {
                        throw SourceException(error)
                    }
                }
            } catch (exc: BlockedException) {
                throw exc
            } catch (exc: SourceException) {
                throw exc
            } catch (exc: Exception) {
                last = System.currentTimeMillis()
                error = (exc.message ?: "network error") + " for $url"
            }
            if (attempt + 1 < attempts) Thread.sleep(2000)
        }
        throw SourceException(error)
    }

    private fun waitTurn() {
        val wait = rateLimitMs - (System.currentTimeMillis() - last)
        if (wait > 0) Thread.sleep(wait)
    }
}
