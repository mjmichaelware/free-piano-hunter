package app.freepianohunter

import android.app.Application
import app.freepianohunter.notify.Notifier
import app.freepianohunter.scan.ScanScheduler

class HunterApp : Application() {
    override fun onCreate() {
        super.onCreate()
        Notifier(this)
        ScanScheduler.ensurePeriodic(this)
    }
}
