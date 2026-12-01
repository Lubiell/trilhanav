package io.github.lubiell.trilhanav;

import android.app.Activity;
import android.content.Intent;
import android.os.Bundle;

/**
 * (2.7.13) Botão do capacete: segurar o botão que chama o assistente de voz do celular faz o Android mandar VOICE_COMMAND
 * (ligação Bluetooth, perfil HFP). Se o dono escolheu o TrilhaNav para isso, o app abre o microfone do capacete só para um
 * comando, sem mostrar tela, e a música volta ao normal depois. Sem o assistente de voz do app ligado, abre o app.
 */
public class TrilhaVoiceCmdActivity extends Activity {
    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        if (TrilhaVoiceService.running()) {
            TrilhaVoiceService.pttStart();
        } else {
            Intent i = getPackageManager().getLaunchIntentForPackage(getPackageName());
            if (i != null) {
                i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                startActivity(i);
            }
        }
        finish();
    }
}
