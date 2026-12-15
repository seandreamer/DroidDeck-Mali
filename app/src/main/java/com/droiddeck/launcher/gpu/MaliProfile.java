/* SPDX-License-Identifier: GPL-3.0-only */
package com.droiddeck.launcher.gpu;

import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** GPU identification only. A matching name does not imply driver compatibility. */
public final class MaliProfile {
    private static final Pattern NAME = Pattern.compile(
            "\\b((?:(?:Mali|Immortalis)-G([0-9]{2,4})|Mali-G2-Ultra-NX)(?:\\s+MC[0-9]+)?)\\b",
            Pattern.CASE_INSENSITIVE);
    private MaliProfile() {}
    public static String name(String text) {
        if (text == null) return "";
        Matcher m = NAME.matcher(text);
        return m.find() ? m.group(1) : "";
    }
    public static int model(String text) {
        if (text == null) return 0;
        Matcher m = NAME.matcher(text);
        if (!m.find()) return 0;
        return m.group(2) == null ? 2 : Integer.parseInt(m.group(2));
    }
    public static boolean isG615(String text) {
        return model(text) == 615;
    }
}
