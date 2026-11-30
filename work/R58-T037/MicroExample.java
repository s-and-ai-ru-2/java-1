public class MicroExample {
    public static void main(String[] args) {
        Integer smallA = Integer.valueOf(6);
        Integer smallB = Integer.valueOf(6);
        Integer largeA = Integer.valueOf(144);
        Integer largeB = Integer.valueOf(144);

        System.out.println("small == : " + (smallA == smallB));
        System.out.println("small compareTo: " + (smallA.compareTo(smallB) == 0));
        System.out.println("large == : " + (largeA == largeB));
        System.out.println("large compareTo: " + (largeA.compareTo(largeB) == 0));
    }
}
