package app.freepianohunter.scan

import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import app.freepianohunter.data.HunterDb
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

class ScanWorker(context: Context, params: WorkerParameters) : CoroutineWorker(context, params) {
    override suspend fun doWork(): Result = withContext(Dispatchers.IO) {
        val manual = inputData.getBoolean(KEY_MANUAL, false)
        val db = HunterDb(applicationContext)
        val last = db.lastRun()?.startedAt
        db.close()
        if (!manual && !ScanEngine.shouldRunScheduled(lastStarted = last)) {
            return@withContext Result.success()
        }
        return@withContext try {
            ScanEngine.run(applicationContext, if (manual) "manual" else "scheduled")
            Result.success()
        } catch (exc: Exception) {
            Result.retry()
        }
    }

    companion object {
        const val KEY_MANUAL = "manual"
    }
}
