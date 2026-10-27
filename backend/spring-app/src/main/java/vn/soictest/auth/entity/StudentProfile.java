package vn.soictest.auth.entity;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "students")
public class StudentProfile {
    @Id
    @Column(name = "studentid")
    private Long studentId;

    @Column(name = "student_code", length = 20, unique = true)
    private String studentCode;

    @Column(name = "major", length = 100)
    private String major;

    @Column(name = "year_of_study")
    private Integer yearOfStudy;

    public StudentProfile() {}

    public StudentProfile(Long studentId, String studentCode, String major, Integer yearOfStudy) {
        this.studentId = studentId;
        this.studentCode = studentCode;
        this.major = major;
        this.yearOfStudy = yearOfStudy;
    }

    public Long getStudentId() { return studentId; }
    public void setStudentId(Long studentId) { this.studentId = studentId; }

    public String getStudentCode() { return studentCode; }
    public void setStudentCode(String studentCode) { this.studentCode = studentCode; }

    public String getMajor() { return major; }
    public void setMajor(String major) { this.major = major; }

    public Integer getYearOfStudy() { return yearOfStudy; }
    public void setYearOfStudy(Integer yearOfStudy) { this.yearOfStudy = yearOfStudy; }
}
