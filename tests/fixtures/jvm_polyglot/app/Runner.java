package app;

import impl.TextReport;

public class Runner {
    public String run() {
        return new TextReport().render();
    }
}
