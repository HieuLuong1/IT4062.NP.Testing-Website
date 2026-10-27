package vn.soictest.auth.entity;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "teachers")
public class TeacherProfile {
    @Id
    @Column(name = "teacherid")
    private Long teacherId;

    @Column(name = "major", length = 100)
    private String major;

    @Column(name = "department", length = 100)
    private String department;

    public TeacherProfile() {}
    public TeacherProfile(Long teacherId, String major, String department) {
        this.teacherId = teacherId;
        this.major = major;
        this.department = department;
    }

    public Long getTeacherId() { return teacherId; }
    public void setTeacherId(Long teacherId) { this.teacherId = teacherId; }
    public String getMajor() { return major; }
    public void setMajor(String major) { this.major = major; }
    public String getDepartment() { return department; }
    public void setDepartment(String department) { this.department = department; }
}

