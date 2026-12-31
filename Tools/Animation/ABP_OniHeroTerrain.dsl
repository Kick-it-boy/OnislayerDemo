(animgraph `AnimGraph`
  ; Base locomotion clips
  (bind Idle (`SequencePlayer`
    :`Sequence` "/Game/hero/KatanaClear_v23/Animations/A_Hero_Idle_Breath.A_Hero_Idle_Breath"
    :`bLoopAnimation` true))
  (bind Run (`SequencePlayer`
    :`Sequence` "/Game/hero/KatanaClear_v23/Animations/A_Hero_Run.A_Hero_Run"
    :`bLoopAnimation` true))
  (bind Jump (`SequencePlayer`
    :`Sequence` "/Game/hero/KatanaClear_v23/Animations/A_Hero_Jump.A_Hero_Jump"
    :`bLoopAnimation` false))
  (bind Locomotion (`BlendListByInt`
    :`BlendPose_0` Idle :`BlendPose_1` Run :`BlendPose_2` Jump
    :`ActiveChildIndex` (`self.MotionState`)
    :`BlendTime` [0.18 0.18 0.12]))

  ; Lower the pelvis only as much as the lower foot requires
  (bind Pelvis (`ModifyBone`
    :`ComponentPose` Locomotion
    :`BoneToModify` (struct :`BoneName` pelvis)
    :`Translation` (`KismetMathLibrary.MakeVector` 0.0 0.0 (`self.PelvisOffset`))
    :`TranslationMode` BMM_Additive
    :`RotationMode` BMM_Ignore
    :`ScaleMode` BMM_Ignore
    :`TranslationSpace` BCS_ComponentSpace))

  ; Independent two-bone leg IK and knee direction
  (bind LeftLeg (`TwoBoneIK`
    :`ComponentPose` Pelvis
    :`IKBone` (struct :`BoneName` foot_l)
    :`EffectorLocation` (`self.LeftFootEffector`)
    :`JointTargetLocation` (`self.LeftKneeTarget`)
    :`EffectorLocationSpace` BCS_ComponentSpace
    :`JointTargetLocationSpace` BCS_ComponentSpace
    :`bAllowStretching` false
    :`bMaintainEffectorRelRot` true
    :`Alpha` (`self.LeftFootAlpha`)))
  (bind RightLeg (`TwoBoneIK`
    :`ComponentPose` LeftLeg
    :`IKBone` (struct :`BoneName` foot_r)
    :`EffectorLocation` (`self.RightFootEffector`)
    :`JointTargetLocation` (`self.RightKneeTarget`)
    :`EffectorLocationSpace` BCS_ComponentSpace
    :`JointTargetLocationSpace` BCS_ComponentSpace
    :`bAllowStretching` false
    :`bMaintainEffectorRelRot` true
    :`Alpha` (`self.RightFootAlpha`)))

  ; Match each sole to the sampled floor normal
  (bind LeftSole (`ModifyBone`
    :`ComponentPose` RightLeg
    :`BoneToModify` (struct :`BoneName` foot_l)
    :`Rotation` (`self.LeftFootRotation`)
    :`TranslationMode` BMM_Ignore
    :`RotationMode` BMM_Replace
    :`ScaleMode` BMM_Ignore
    :`RotationSpace` BCS_ComponentSpace
    :`Alpha` (`self.LeftFootAlpha`)))
  (bind RightSole (`ModifyBone`
    :`ComponentPose` LeftSole
    :`BoneToModify` (struct :`BoneName` foot_r)
    :`Rotation` (`self.RightFootRotation`)
    :`TranslationMode` BMM_Ignore
    :`RotationMode` BMM_Replace
    :`ScaleMode` BMM_Ignore
    :`RotationSpace` BCS_ComponentSpace
    :`Alpha` (`self.RightFootAlpha`)))

  ; Restrained hand support when a wall is within reach
  (bind LeftHand (`TwoBoneIK`
    :`ComponentPose` RightSole
    :`IKBone` (struct :`BoneName` hand_l)
    :`EffectorLocation` (`self.LeftHandEffector`)
    :`JointTargetLocation` (`self.LeftElbowTarget`)
    :`EffectorLocationSpace` BCS_ComponentSpace
    :`JointTargetLocationSpace` BCS_ComponentSpace
    :`bAllowStretching` false
    :`bMaintainEffectorRelRot` true
    :`Alpha` (`self.LeftHandAlpha`)))
  (bind RightHand (`TwoBoneIK`
    :`ComponentPose` LeftHand
    :`IKBone` (struct :`BoneName` hand_r)
    :`EffectorLocation` (`self.RightHandEffector`)
    :`JointTargetLocation` (`self.RightElbowTarget`)
    :`EffectorLocationSpace` BCS_ComponentSpace
    :`JointTargetLocationSpace` BCS_ComponentSpace
    :`bAllowStretching` false
    :`bMaintainEffectorRelRot` true
    :`Alpha` (`self.RightHandAlpha`)))
  (bind Output (`Root` :`Result` RightHand)))
