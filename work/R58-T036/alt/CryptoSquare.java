class CryptoSquare {

    private final String ciphertext;

    CryptoSquare(String plaintext) {
        this.ciphertext = encode(plaintext);
    }

    String getCiphertext() {
        return ciphertext;
    }

    private static String encode(String plaintext) {
        StringBuilder normalized = new StringBuilder();
        for (int i = 0; i < plaintext.length(); i++) {
            char ch = plaintext.charAt(i);
            if (Character.isLetterOrDigit(ch)) {
                normalized.append(Character.toLowerCase(ch));
            }
        }

        int len = normalized.length();
        if (len == 0) {
            return "";
        }

        int cols = (int) Math.ceil(Math.sqrt(len));
        int rows = (len + cols - 1) / cols;

        StringBuilder out = new StringBuilder(rows * cols + cols - 1);
        for (int c = 0; c < cols; c++) {
            if (c > 0) {
                out.append(' ');
            }
            for (int r = 0; r < rows; r++) {
                int idx = r * cols + c;
                out.append(idx < len ? normalized.charAt(idx) : ' ');
            }
        }
        return out.toString();
    }
}
