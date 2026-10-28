package vn.soictest;

import java.net.*;
import java.net.http.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.time.Duration;
import java.util.concurrent.*;
import java.util.regex.Pattern;

/** Test terminal trên Java + PostgreSQL + C thật. Không in token/password.
 * argv: baseUrl, tokenFile, normal/resume/expired. Chỉ JDK, không cần jq/Python. */
public class AuthHttpSmoke {
    private static final HttpClient HTTP=HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(3)).build();
    private static String base;
    private static String request(String method,String path,String body,String token,int expected) throws Exception {
        var builder=HttpRequest.newBuilder(URI.create(base+path)).timeout(Duration.ofSeconds(10));
        if(token!=null) builder.header("Authorization","Bearer "+token);
        if(body!=null) builder.header("Content-Type","application/json");
        builder.method(method,body==null?HttpRequest.BodyPublishers.noBody():HttpRequest.BodyPublishers.ofString(body));
        var response=HTTP.send(builder.build(),HttpResponse.BodyHandlers.ofString());
        if(response.statusCode()!=expected) throw new AssertionError(method+" "+path+": expected "+expected+", got "+response.statusCode());
        return response.body();
    }
    private static String login(String name) throws Exception {
        String json=request("POST","/api/v1/auth/login","{\"usernameOrEmail\":\""+name+"\",\"password\":\"DemoPass123!\"}",null,200);
        var match=Pattern.compile("\"token\"\\s*:\\s*\"([0-9a-f]{64})\"").matcher(json);
        if(!match.find()) throw new AssertionError("Missing token");
        return match.group(1);
    }
    private static void contains(String actual,String expected) {
        if(!actual.contains(expected)) throw new AssertionError("Response missing "+expected);
    }
    private static class Replies implements WebSocket.Listener {
        final BlockingQueue<String> messages=new LinkedBlockingQueue<>();
        final StringBuilder partial=new StringBuilder();
        public void onOpen(WebSocket socket) { socket.request(1); }
        public CompletionStage<?> onText(WebSocket socket,CharSequence data,boolean last) {
            partial.append(data);
            if(last) {messages.add(partial.toString());partial.setLength(0);}
            socket.request(1);return CompletableFuture.completedFuture(null);
        }
        String next() throws Exception {
            String value=messages.poll(10,TimeUnit.SECONDS);
            if(value==null) throw new AssertionError("WebSocket timeout");
            return value;
        }
    }
    public static void main(String[] args) throws Exception {
        base=args[0];Path tokenFile=Path.of(args[1]);String mode=args[2];
        if(mode.equals("resume")) {
            request("GET","/api/v1/auth/me",null,Files.readString(tokenFile),200);
            System.out.println("PASS: session survives Java restart");return;
        }
        if(mode.equals("expired")) {
            String token=login("student1");Thread.sleep(2200);
            request("GET","/api/v1/auth/me",null,token,401);
            System.out.println("PASS: real-time expiry over HTTP");return;
        }
        request("GET","/api/v1/health",null,null,200);
        request("GET","/api/v1/auth/me",null,null,401);
        request("POST","/api/v1/auth/login","{\"usernameOrEmail\":\"student1\",\"password\":\"wrong\"}",null,401);
        String student=login("student1");
        request("GET","/api/v1/auth/me",null,student,200);
        request("GET","/api/v1/admin/users",null,student,403);
        contains(request("GET","/api/v1/attempts/1/result",null,student,200),"score");
        String other=login("student2");
        request("GET","/api/v1/attempts/1/result",null,other,404);
        String teacher=login("teacher1");
        request("GET","/api/v1/attempts/1/result",null,teacher,200);
        request("GET","/api/v1/admin/users",null,teacher,403);
        String admin=login("admin");
        String users=request("GET","/api/v1/admin/users",null,admin,200);
        if(users.contains("passwordHash")||users.contains("password_hash")) throw new AssertionError("Password hash exposed");

        // Một user login đồng thời qua hai HTTP request thật trên PostgreSQL.
        var first=CompletableFuture.supplyAsync(()->{try{return login("student1");}catch(Exception e){throw new CompletionException(e);}});
        var second=CompletableFuture.supplyAsync(()->{try{return login("student1");}catch(Exception e){throw new CompletionException(e);}});
        String a=first.get(15,TimeUnit.SECONDS),b=second.get(15,TimeUnit.SECONDS);
        int valid=0;
        for(String token:new String[]{a,b}) {
            var r=HTTP.send(HttpRequest.newBuilder(URI.create(base+"/api/v1/auth/me")).header("Authorization","Bearer "+token).build(),HttpResponse.BodyHandlers.ofString());
            if(r.statusCode()==200) valid++;
            else if(r.statusCode()!=401) throw new AssertionError("Unexpected concurrent status");
        }
        if(valid!=1) throw new AssertionError("Single session concurrency failed");
        student=login("student1");

        // Chứng minh backend cấp quyền theo cùng user token ở cả đường TCP và WebSocket.
        int tcpPort=Integer.parseInt(System.getenv("AUTH_TEST_TCP_PORT"));
        try(var socket=new Socket("127.0.0.1",tcpPort)) {
            socket.setSoTimeout(6000);
            var writer=new java.io.BufferedWriter(new java.io.OutputStreamWriter(socket.getOutputStream(),StandardCharsets.UTF_8));
            var reader=new java.io.BufferedReader(new java.io.InputStreamReader(socket.getInputStream(),StandardCharsets.UTF_8));
            writer.write("{\"version\":1,\"requestId\":\"tcp-auth\",\"type\":\"AUTH\",\"token\":\""+student+"\"}\n");writer.flush();
            contains(reader.readLine(),"AUTH_SUCCESS");
            writer.write("{\"version\":1,\"requestId\":\"tcp-denied\",\"type\":\"ANSWER_UPDATE\",\"token\":\""+other+"\",\"payload\":{\"attemptId\":1}}\n");writer.flush();
            String denied=reader.readLine();
            contains(denied,"ERROR");contains(denied,"REQUEST_REJECTED");contains(denied,"tcp-denied");
        }
        Replies replies=new Replies();
        WebSocket ws=HTTP.newWebSocketBuilder().header("Origin","http://localhost:5173")
            .buildAsync(URI.create(base.replace("http://","ws://")+"/ws/exam"),replies).join();
        try {
            ws.sendText("{\"type\":\"AUTH\",\"token\":\""+student+"\"}",true).join();
            contains(replies.next(),"AUTH_SUCCESS");
            // sessionId=1: student1 đã tham gia phòng; Java xác minh rồi NOT_IMPLEMENTED.
            ws.sendText("{\"version\":1,\"requestId\":\"ws-start\",\"type\":\"START_ATTEMPT\",\"payload\":{\"sessionId\":1}}",true).join();
            contains(replies.next(),"NOT_IMPLEMENTED");
            request("POST","/api/v1/auth/logout",null,student,200);
            ws.sendText("{\"type\":\"HEARTBEAT\"}",true).join();
            contains(replies.next(),"AUTH_REJECTED");
        } finally { ws.sendClose(WebSocket.NORMAL_CLOSURE,"done").join(); }
        request("GET","/api/v1/auth/me",null,student,401);
        // Đăng ký thật -> PENDING -> admin duyệt -> login bằng MSSV/email.
        String registration=request("POST","/api/v1/auth/register",
            "{\"fullname\":\"Smoke Student\",\"email\":\"smoke245678@sis.hust.edu.vn\",\"role\":\"STUDENT\",\"password\":\"DemoPass123!\"}",null,201);
        var id=Pattern.compile("\"id\"\\s*:\\s*(\\d+)").matcher(registration);
        if(!id.find()) throw new AssertionError("Missing registered id");
        request("POST","/api/v1/auth/login","{\"usernameOrEmail\":\"20245678\",\"password\":\"DemoPass123!\"}",null,403);
        request("POST","/api/v1/admin/registrations/"+id.group(1)+"/approve",null,admin,200);
        login("20245678");login("smoke245678@sis.hust.edu.vn");
        Files.writeString(tokenFile,login("student1"));
        System.out.println("PASS: PostgreSQL HTTP login, approval, concurrency, roles, ownership, logout");
        System.out.println("PASS: WebSocket -> C TCP -> internal Java authentication/permission");
    }
}
