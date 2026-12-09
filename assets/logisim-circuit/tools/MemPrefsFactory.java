import java.util.*;
import java.util.concurrent.*;
import java.util.prefs.*;

/** In-memory PreferencesFactory so Logisim can run without touching the Windows registry. */
public class MemPrefsFactory implements PreferencesFactory {
    static final MemPrefs USER = new MemPrefs(null, "");
    static final MemPrefs SYSTEM = new MemPrefs(null, "");

    @Override
    public Preferences userRoot() {
        return USER;
    }

    @Override
    public Preferences systemRoot() {
        return SYSTEM;
    }
}

class MemPrefs extends AbstractPreferences {
    private final Map<String, String> map = new ConcurrentHashMap<>();
    private final Map<String, MemPrefs> kids = new ConcurrentHashMap<>();

    MemPrefs(AbstractPreferences parent, String name) {
        super(parent, name);
    }

    @Override
    protected void putSpi(String key, String value) {
        map.put(key, value);
    }

    @Override
    protected String getSpi(String key) {
        return map.get(key);
    }

    @Override
    protected void removeSpi(String key) {
        map.remove(key);
    }

    @Override
    protected void removeNodeSpi() {
    }

    @Override
    protected String[] keysSpi() {
        return map.keySet().toArray(new String[0]);
    }

    @Override
    protected String[] childrenNamesSpi() {
        return kids.keySet().toArray(new String[0]);
    }

    @Override
    protected AbstractPreferences childSpi(String name) {
        return kids.computeIfAbsent(name, n -> new MemPrefs(this, n));
    }

    @Override
    protected void syncSpi() {
    }

    @Override
    protected void flushSpi() {
    }
}
