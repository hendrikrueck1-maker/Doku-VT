package de.dokuvt.app;

import android.os.Bundle;
import androidx.activity.EdgeToEdge;
import com.getcapacitor.BridgeActivity;

public class MainActivity extends BridgeActivity {

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        registerPlugin(ApkUpdatePlugin.class);   // Update direkt in der App installieren (ab 2.11.1)
        super.onCreate(savedInstanceState);
        EdgeToEdge.enable(this);
    }
}
