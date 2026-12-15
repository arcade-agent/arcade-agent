package impl

import api.Report

class TextReport : Report {
    override fun render(): String = "ready"
}
