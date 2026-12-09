package io.github.lubiell.trilhanav;

import android.app.Activity;
import android.content.Intent;
import android.os.Bundle;
import android.os.SystemClock;

/**
 * (2.7.13) Botão do capacete: segurar o botão que chama o assistente de voz do celular faz o Android mandar VOICE_COMMAND
 * (ligação Bluetooth, perfil HFP). Se o dono escolheu o TrilhaNav para isso, o app abre o microfone do capacete só para um
 * comando, sem mostrar tela, e a música volta ao normal depois. Sem o assistente de voz do app ligado, abre o app.
 */
public class TrilhaVoiceCmdActivity extends Activity {
    /** (2.7.14) a tela é exportada (o Bluetooth do sistema precisa chamá-la): repetição em menos de 1,5 s ou mais de 6 por minuto é ignorada,
     *  para outro app não ficar abrindo o microfone do capacete */
    private static long last = 0, minT0 = 0;
    private static int perMin = 0;

    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        long now = SystemClock.elapsedRealtime();
        boolean dup = now - last < 1500;
        if (now - minT0 > 60000) { minT0 = now; perMin = 0; }
        last = now;
        if (dup || ++perMin > 6) { TrilhaNativePlugin.alog("botão do capacete repetido: ignorado"); finish(); return; }
        // (2.7.14) o assistente pode seguir rodando sem a tela do app (tirado dos recentes): aí ninguém ouviria o comando; abre o app
        if (TrilhaVoiceService.running() && TrilhaVoiceService.sink != null) {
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
