package vn.soictest.attempt;

import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import vn.soictest.security.UserPrincipal;

/** Spring nhận URL, chuyển id thành long và lấy user đã xác thực từ filter.
 * Controller không nhận ownerId/role do client tự khai để quyết định quyền. */
@RestController
@RequestMapping("/api/v1/attempts")
public class AttemptResultController {
    private final AttemptResultService results;

    public AttemptResultController(AttemptResultService results) {
        this.results = results;
    }

    @GetMapping("/{id}/result")
    public AttemptResultService.Result get(@AuthenticationPrincipal UserPrincipal user, @PathVariable long id) {
        return results.get(user, id);
    }
}
